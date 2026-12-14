# Review Lookup for Anki

During a review, press **F8** for a short Codex explanation inside Anki or **F9** to search Google in your browser. Both commands are also under **Tools**.

Choose a highlighted phrase, a revealed cloze or the visible side of the card. Check the preview before you send it. Nothing is sent automatically.

## Install

1. Get the `.ankiaddon` file or [build it from source](#build-from-source).
2. In Anki desktop, open **Tools → Add-ons → Install from file**, select the file and restart Anki.
3. For explanations, install [Codex CLI](https://developers.openai.com/codex/cli) 0.147.0 or newer and sign in. Google Search works without Codex.

If Anki can’t find Codex, open **Tools → Add-ons → Review Lookup for Anki → Config** and set `codex_path` to the full path of the executable. On macOS, Anki checks Homebrew locations even when you launch it from Finder.

## Keyboard and controller

Map controller buttons to **F8** and **F9** with a keyboard mapper. The add-on doesn’t include a controller driver. Use the arrow keys to choose text, Tab to move between controls, Space to press the focused button and Escape to close the preview.

To change the keys, edit `explain_shortcut` and `google_shortcut` in **Config** and restart Anki. Avoid shortcuts the reviewer already uses.

## Privacy

The preview shows exactly which card text you’ll share. It excludes hidden fields, attachments and deck metadata.

- **Google** receives the preview as a search query in your default browser.
- **Codex** receives the preview through your signed-in CLI. Your plan’s usage limits and charges apply. The CLI handles sign-in. Each lookup runs in a temporary folder in a one-time, read-only session with shell, browser and plugin tools disabled. The answer appears as plain text.

## Build from source

```sh
python3 -m unittest discover -s tests -v
python3 build_ankiaddon.py
```

The build creates `dist/review-lookup-0.1.0.ankiaddon` using the [Anki add-on format](https://docs.ankiweb.net/addons/sharing).

This release targets Anki desktop 26.09.5 with Qt 6. Installation and review were tested on macOS with sample cards and a local stand-in for Codex. AnkiMobile and AnkiDroid aren’t supported.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support Review Lookup on Ko-fi"></a>
