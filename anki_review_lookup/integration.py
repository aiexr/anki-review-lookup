"""Main-window reviewer UI; nothing is sent until the preview's Send button is clicked."""

import json
import tempfile
from dataclasses import dataclass, field

from aqt import gui_hooks, mw
from aqt.qt import (
    QAction, QComboBox, QCoreApplication, QDesktopServices, QDialog, QHBoxLayout, QLabel,
    QPlainTextEdit, QProcess, QPushButton, QShortcut, QKeySequence, QTimer,
    QUrl, QVBoxLayout, Qt,
)

from . import core


_CODEX_FAILED = "Codex failed. Check Codex 0.147.0+, sign-in, and network access."
_CODEX_OVERSIZED = "Codex response exceeded the 32 KiB limit."
_CARD_UNAVAILABLE = "Card text is unavailable. Select text on the card and try again."


@dataclass(eq=False)
class _CodexRun:
    process: QProcess
    timer: QTimer
    temp: tempfile.TemporaryDirectory
    dialog: QDialog
    status: QLabel
    preview: QPlainTextEdit
    stamp: tuple
    prompt: bytes
    output: bytearray = field(default_factory=bytearray)
    failure: str | None = None


class ReviewLookup:
    def __init__(self):
        self.generation = 0
        self.pending = None
        self.dialog = None
        self.run = None
        try:
            self.config = mw.addonManager.getConfig(__package__) or {}
        except (TypeError, ValueError):
            self.config = {}
        if not isinstance(self.config, dict):
            self.config = {}

        self.explain_action = QAction("Explain with Codex", mw)
        self.google_action = QAction("Search Google", mw)
        mw.form.menuTools.addAction(self.explain_action)
        mw.form.menuTools.addAction(self.google_action)
        self.explain_action.triggered.connect(lambda: self.lookup("codex"))
        self.google_action.triggered.connect(lambda: self.lookup("google"))

        first = self._key("explain_shortcut", "F8")
        second = self._key("google_shortcut", "F9")
        if first.toString(QKeySequence.SequenceFormat.PortableText) == second.toString(QKeySequence.SequenceFormat.PortableText):
            first, second = QKeySequence("F8"), QKeySequence("F9")
        self.explain_shortcut = QShortcut(first, mw)
        self.google_shortcut = QShortcut(second, mw)
        for shortcut in (self.explain_shortcut, self.google_shortcut):
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.setAutoRepeat(False)
        self.explain_shortcut.activated.connect(lambda: self.lookup("codex"))
        self.google_shortcut.activated.connect(lambda: self.lookup("google"))
        gui_hooks.state_did_change.append(self._state_changed)
        gui_hooks.reviewer_did_show_question.append(self._card_changed)
        gui_hooks.reviewer_did_show_answer.append(self._card_changed)
        QCoreApplication.instance().aboutToQuit.connect(self._shutdown)
        self._availability()

    def _key(self, name, fallback):
        value = self.config.get(name)
        if isinstance(value, str) and value.strip():
            sequence = QKeySequence.fromString(value.strip(), QKeySequence.SequenceFormat.PortableText)
            if sequence.count() == 1 and sequence[0].key() not in (Qt.Key.Key_unknown, 0):
                return sequence
        return QKeySequence(fallback)

    def _active(self):
        reviewer = getattr(mw, "reviewer", None)
        card = getattr(reviewer, "card", None)
        return bool(mw.state == "review" and reviewer and card and getattr(card, "id", None))

    def _available(self):
        return self.pending is None and self.dialog is None and self.run is None and self._active()

    def _availability(self):
        enabled = self._available()
        self.explain_action.setEnabled(enabled)
        self.google_action.setEnabled(enabled)
        self.explain_shortcut.setEnabled(enabled)
        self.google_shortcut.setEnabled(enabled)

    def _clear_pending(self):
        timer, self.pending = self.pending, None
        if timer is not None:
            timer.stop()
            timer.deleteLater()

    def _cancel_pending(self):
        self.generation += 1
        self._clear_pending()
        if self.dialog is not None:
            self.dialog.reject()

    def _shutdown(self):
        self._cancel_pending()
        run = self.run
        if run is not None:
            # The dialog's close has killed the child. Don't leave reap/cleanup to the event loop.
            run.process.waitForFinished(1500)
            if self.run is run and run.process.state() == QProcess.ProcessState.NotRunning:
                self._finished(run)

    def _state_changed(self, new_state, old_state):
        self._cancel_pending()
        self._availability()

    def _card_changed(self, *args):
        self._cancel_pending()
        self._availability()

    def lookup(self, kind):
        if not self._available():
            return
        reviewer = mw.reviewer
        card = reviewer.card
        self.generation += 1
        stamp = (self.generation, id(reviewer), id(card), card.id, reviewer.state)
        timer = QTimer(mw)
        timer.setSingleShot(True)
        self.pending = timer

        def settle():
            if self.pending is not timer:
                return False
            self._clear_pending()
            if not self._current(stamp):
                self._availability()
                return False
            return True

        def unavailable():
            if settle():
                self._message(_CARD_UNAVAILABLE)

        def received(raw):
            if not settle():
                return
            try:
                data = json.loads(raw)
            except (ValueError, TypeError, RecursionError):
                self._message(_CARD_UNAVAILABLE)
                return
            options = core.choices(data)
            if not options:
                self._message("No useful visible text. Select text on the card and try again.")
                return
            self._preview(kind, options, stamp)

        timer.timeout.connect(unavailable)
        timer.start(2000)
        self._availability()
        try:
            reviewer.web.evalWithCallback(core.VISIBLE_JS, received)
        except (AttributeError, RuntimeError):
            unavailable()

    def _current(self, stamp):
        gen, reviewer_id, card_object_id, card_id, state = stamp
        if self.generation != gen or not self._active():
            return False
        reviewer = mw.reviewer
        card = reviewer.card
        return (id(reviewer) == reviewer_id and id(card) == card_object_id
                and card.id == card_id and reviewer.state == state)

    def _message(self, text):
        # A focused, dismissible dialog; no card or account data in the message.
        dialog = QDialog(mw)
        dialog.setWindowTitle("Review Lookup")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(text))
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        self._open_dialog(dialog, close)

    def _preview(self, kind, options, stamp):
        dialog = QDialog(mw)
        dialog.setWindowTitle("Explain with Codex" if kind == "codex" else "Search Google")
        dialog.setMinimumWidth(460)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Choose visible text to send. Nothing is sent until you press Send."))
        combo = QComboBox(dialog)
        for label, value in options:
            combo.addItem(label, value)
        layout.addWidget(combo)
        preview = QPlainTextEdit(dialog)
        preview.setReadOnly(True)
        preview.setTabChangesFocus(True)
        preview.setAccessibleName("Exact text to send")
        layout.addWidget(preview)
        layout.addWidget(QLabel("Codex CLI may incur usage charges." if kind == "codex"
                                else "Google will receive your search query."))
        status = QLabel("", dialog)
        layout.addWidget(status)
        buttons = QHBoxLayout()
        cancel = QPushButton("Cancel", dialog)
        send = QPushButton("Send to Codex" if kind == "codex" else "Search Google", dialog)
        for button in (send, cancel):
            button.setAutoDefault(False)
            button.setDefault(False)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        QDialog.setTabOrder(combo, preview)
        QDialog.setTabOrder(preview, send)
        QDialog.setTabOrder(send, cancel)

        def update():
            text = combo.currentData()
            preview.setPlainText(core.normalize(text, core.MAX_QUERY if kind == "google" else core.MAX_VISIBLE))
        combo.currentIndexChanged.connect(update)
        update()

        def approve():
            if self.dialog is not dialog or not send.isEnabled():
                return
            if not self._current(stamp):
                dialog.reject()
                return
            text = preview.toPlainText()
            if not text:
                return
            send.setEnabled(False)  # Also prevents a held button or key from sending twice.
            combo.setEnabled(False)
            if kind == "google":
                url = core.google_url(text)
                if not QDesktopServices.openUrl(QUrl(url)):
                    status.setText("Could not open Google. Check your default browser.")
                else:
                    dialog.accept()
            else:
                cancel.setText("Cancel request")
                status.setText("Waiting for Codex…")
                self._run_codex(text, dialog, status, preview, stamp)

        send.clicked.connect(approve)
        cancel.clicked.connect(dialog.reject)
        self._open_dialog(dialog, combo)

    def _open_dialog(self, dialog, focus):
        self.dialog = dialog
        dialog.finished.connect(lambda _: self._dialog_closed(dialog))
        self._availability()
        focus.setFocus()
        dialog.open()

    def _dialog_closed(self, dialog):
        if self.dialog is not dialog:
            return
        self.dialog = None
        dialog.deleteLater()
        run = self.run
        if run is not None and run.dialog is dialog:
            self._abort(run, "Codex request cancelled.")
        self._availability()
        if self._active():
            mw.reviewer.web.setFocus()

    def _run_codex(self, text, dialog, status, preview, stamp):
        path = core.executable_path(self.config.get("codex_path"))
        if not path:
            status.setText("Codex CLI not found. Install Codex 0.147.0+ and sign in; "
                           "configure its absolute executable path if needed.")
            return
        try:
            temp = tempfile.TemporaryDirectory(prefix="anki-review-lookup-")
        except OSError:
            status.setText("Could not create a temporary folder for Codex. "
                           "Check temporary-folder permissions and available disk space.")
            return

        proc = QProcess(mw)
        timer = QTimer(proc)
        timer.setSingleShot(True)
        run = _CodexRun(proc, timer, temp, dialog, status, preview, stamp, core.codex_prompt(text))
        self.run = run
        proc.setProgram(path)
        proc.setArguments(list(core.CODEX_ARGS))
        proc.setWorkingDirectory(temp.name)
        proc.setStandardErrorFile(QProcess.nullDevice())
        proc.started.connect(lambda: self._started(run))
        proc.readyReadStandardOutput.connect(lambda: self._read_output(run))
        proc.errorOccurred.connect(lambda _: self._abort(run, _CODEX_FAILED))
        proc.finished.connect(lambda code, exit_status: self._finished(
            run, code == 0 and exit_status == QProcess.ExitStatus.NormalExit))
        timer.timeout.connect(lambda: self._abort(run, "Codex timed out; request cancelled."))
        timer.start(core.timeout_seconds(self.config.get("timeout_seconds")) * 1000)
        proc.start()

    def _started(self, run):
        if self.run is not run:
            return
        if run.failure is not None:
            run.process.kill()
            return
        run.process.write(run.prompt)
        run.process.closeWriteChannel()
        run.prompt = b""

    @staticmethod
    def _drain(run):
        room = core.MAX_OUTPUT - len(run.output)
        if run.process.bytesAvailable() > room:
            return False
        chunk = run.process.read(room + 1)
        if chunk:
            run.output.extend(bytes(chunk))
        return len(run.output) <= core.MAX_OUTPUT

    def _read_output(self, run):
        if self.run is run and run.failure is None and not self._drain(run):
            self._abort(run, _CODEX_OVERSIZED)

    def _abort(self, run, reason):
        if self.run is not run:
            return
        if run.failure is None:
            run.failure = reason
        run.prompt = b""
        run.timer.stop()
        if run.process.state() == QProcess.ProcessState.NotRunning:
            self._finished(run)
        else:
            run.process.kill()

    def _finished(self, run, succeeded=False):
        if self.run is not run:
            return
        self.run = None
        run.timer.stop()
        show = self.dialog is run.dialog and self._current(run.stamp)
        failure = run.failure
        answer = ""
        if show and failure is None:
            if not succeeded:
                failure = _CODEX_FAILED
            elif not self._drain(run):
                failure = _CODEX_OVERSIZED
            else:
                answer = run.output.decode("utf-8", errors="replace").strip()
                if not answer:
                    failure = "Codex returned no answer. Check Codex 0.147.0+, sign-in, and network access."

        run.process.deleteLater()
        run.prompt = b""
        run.output.clear()
        try:
            run.temp.cleanup()
        except OSError:
            failure = failure or "Could not clean up Codex's temporary folder. Check temporary-folder permissions."
        self._availability()
        if show:
            if failure:
                run.status.setText(failure)
            else:
                run.preview.setPlainText(answer)
                run.preview.setAccessibleName("Codex plain-text answer")
                run.status.setText("Codex answer (plain text)")
