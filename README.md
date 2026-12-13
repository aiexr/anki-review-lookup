# Review Lookup for Anki

Look something up without losing your place in a review. Highlight a phrase, choose a revealed cloze, or use the visible side of the card.

| While reviewing | Action |
| --- | --- |
| **F8** | Ask Codex for a short explanation |
| **F9** | Search Google in your browser |

Choose what to send in the preview, then confirm. Both commands also appear under **Tools**. Codex’s answer opens inside Anki as plain text.

## Set up

1. Download or [build](#build-from-source) the `.ankiaddon` file.
2. In Anki desktop, open **Tools → Add-ons → Install from file** and select it. Restart Anki.
3. For explanations, install [Codex CLI](https://developers.openai.com/codex/cli) 0.147.0 or newer and sign in there. Google Search does not require Codex.

If Anki can’t find Codex, go to **Tools → Add-ons → Review Lookup for Anki → Config** and set `codex_path` to the absolute executable path. On macOS, launching from Finder can give Anki a different PATH than your terminal. Homebrew locations are checked automatically.

### Use a controller

Map two controller buttons to **F8** and **F9** with your usual keyboard mapper. Use the arrow keys to choose what to look up, Tab to move between controls, Space to confirm on the focused button, and Escape to close. No controller driver is included.

To change the two bindings, edit `explain_shortcut` and `google_shortcut` in **Config** and restart Anki. Pick keys that aren’t already in use in your reviewer.

## Privacy

- **Google** receives the confirmed preview as a search query in your default browser.
- **Codex** receives the confirmed preview as study text via your own signed-in CLI. Your Codex plan and usage limits apply. The add-on starts an ephemeral, read-only session in a temporary folder with shell, browser, plugin and other agent tools disabled; it never reads or handles your credentials.
- Nothing is sent automatically. Hidden card fields, attachments and deck metadata are not included. Check the preview before sending anything sensitive.

## Build from source

```sh
python3 -m unittest discover -s tests -v
python3 build_ankiaddon.py
```

The archive is written to `dist/review-lookup-0.1.0.ankiaddon` and follows the [Anki add-on packaging guide](https://docs.ankiweb.net/addons/sharing).

The first release targets Anki desktop 26.09.5 with Qt 6. The installer and reviewer flow were tested on macOS with synthetic cards and a local Codex substitute. It is not an add-on for AnkiMobile or AnkiDroid.

## Support

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support Review Lookup on Ko-fi"></a>
