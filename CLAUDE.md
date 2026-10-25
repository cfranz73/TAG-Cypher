# TAG Cypher

Kid-friendly shift-cipher ring. Two versions that must always agree: the PySide6 desktop app (`tag_cypher.py` and friends) and the static website (`website/`).

## Standing rule

Any change to the desktop app must be mirrored in the website in the same session, and vice versa. Run parity tests in both before reporting done.

- Parity tests: `.venv\Scripts\python.exe -m pytest` runs `tests/test_cipher.py`, `tests/test_print_layout.py` and `tests/test_js_parity.py`.
  The JS test runs `website/cipher.js` and `website/print_layout.js` inside Qt's JS engine against the same `tests/vectors.json` the Python tests read. The same vectors can be run in a browser: serve the project root and open `/tests/js/run.html` (Node.js is not required).
- Rebuild the exe with `build_exe.bat` and launch it; test the website through the `website` server in `.claude/launch.json` (port 8765).

## Layout

- `cipher.py` (pure) / `website/cipher.js`: encrypt / decrypt.
- `print_layout.py` (pure, no Qt) / `website/print_layout.js`: worksheet layout maths (tab expansion, row splitting, cells, fit-to-width, pagination). Keep them line-for-line equivalent; add a case to `tests/vectors.json` for every new rule.
- `worksheet.py` (page engine: the one paint function for preview, print and PDF) + `preview.py` (the Preview window: the only print window, no separate worksheet button) / `website/worksheet.js` (the Preview's on-page pages) + the Preview controls in `website/app.js`.
- `art/output_###.png` are the Preview backgrounds; `build_assets.py` (run by `build_exe.bat`) regenerates the website's pictures and the exe's bundled art.
- Settings: `%APPDATA%\TAGCypher\settings.json` (app), `localStorage` key `tagcypher` (website).
