# TAG Cypher

A digital twin of the 3D-printed shift-cipher ring. Type a message, turn the inner ring, and get a secret code. Preview it on old parchment paper and print it with the Secret Key so a friend can decode it with their own ring.

## Run
- Double-click **Run TAG Cypher.bat** (no console window), or `.venv\Scripts\pythonw.exe tag_cypher.py`.
- Tests: `.venv\Scripts\python.exe -m pytest`

## Using it
- **Turn the rings:** drag the inner ring in a circle, or grab the big outside letters to turn the outer ring by hand (the mouse wheel works over either one), use the mouse wheel, Left/Right arrows (after clicking the ring), or the ◀ ▶ buttons. It snaps to the nearest letter, with a click sound for each letter.
- **Secret Key display:** shows the letters lined up at the 12 o'clock marker as `Outer → Inner` (for example `F → K`). The same line goes under the code in Preview and prints with it.
- **?** moves both rings to random letters and picks a random Secret Key (boing sound). **Reset** sends both rings home to `A → A` (blink sound).
- **Spin** spins the ring for 12 seconds: a short slow wind-up backwards, then a fast spin in a random direction that slows onto a random letter. The outer ring starts 1.33 seconds later, spins the other way and also lands on a random letter, so after a spin the Secret Key is how far the inner ring is turned *relative to* the outer ring.
- **∞** is an endless Spin: same wind-up and outer-ring behaviour, but it keeps going (spin sound loops) until you click the wheel or press ∞ again, which snaps both rings onto letters.
- **Encrypt / Decrypt** switches direction. In Decrypt mode, paste the code into the top box and set the ring to the key.
- Each text box has its own **Clear** button and a copy icon. The top box also has **Paste**, handy for pasting a code from a friend. **Copy Key & Code** copies the code plus the Secret Key line.
- **Preview**, the speaker (sound on/off) button, **Theme** and **Copy Key & Code** sit in the top row, right next to Encrypt and Decrypt (the sound setting is remembered).
- **Preview** shows the Secret Code on a background picture. Pick any installed font, a size, a color and a **Background** (a list with a small thumbnail for each, plus ▲ ▼ buttons to step through it); the Secret Key line underneath is always Comic Sans. The two icon buttons left of **Print** switch the page between portrait and landscape (landscape turns the background picture on its side). **Print** in the preview prints the page as shown, in the chosen orientation. On the website, the **PC Fonts** button (Chrome/Edge) lists the fonts installed on your computer.
- **Theme** (next to the speaker button) re-tints the whole app (buttons, borders, ring, text boxes) to the color you pick; it keeps the dark look and is remembered. Pick the original purple `#b44cff` to go back. On the website the color windows (Theme Color, Preview letter color, note text/highlight color) are a full picker with basic and custom colors, a spectrum, RGB/HSV/HTML fields and, in Chrome/Edge, a Pick Screen Color eyedropper, like the app's.
- **Worksheet** (top row) prints a worksheet kids can decode by hand: every letter of the Secret Code gets an answer line under it, the layout matches what you typed (blank lines, indents, tabs as 4 spaces, double and trailing spaces are kept; a monospace font is used, long lines break at a character with a small ↪ in the margin). The preview and the print/PDF come from the same drawing code. Choose Letter or A4, orientation, size (50-200 %, or "Fit to width"), margins in mm, "Add answer lines" and "Include my Secret Code?" (also prints your message, without lines). "Saved settings" remembers a scale and margins under a name (for example for a pre-printed paper), and "Load picture (preview only)" shows a scan of that paper under the preview without ever printing it. On the website the same panel is on the page and uses the browser's print (choose "Save as PDF" there).
- **Easter egg:** when the Secret Key reads `C → F`, the middle of the ring shows the TAG Team Software logo (`art/tagteamsoftware.png`, masked to the circle) instead of "TAG CYPHER", but only once the wheel has stopped.
- **Personal Note** box (under the Preview row; the box starts with the hint "Hello my friend, here is where you can type a note."): type a note for your friend and style it like a little word processor: font, size, **bold**, *italic*, underline, strikethrough, text color, highlight color, left/center/right alignment, and pictures. It has its own Clear and Copy buttons (Copy keeps the fonts and colors), and your message is remembered next time.
- **Adding backgrounds:** drop new images named `output_###.png` (for example `output_6.png`) into the `art` folder and run **build_exe.bat**. Only files with that name pattern are listed. The build bundles them into the exe and also regenerates the website's backgrounds (`website/art/bg/` and `website/art/backgrounds.js`) via `build_assets.py`, so both stay in sync.
- The last key, window size and Preview font/size/color are saved in `%APPDATA%\TAGCypher\settings.json`.

## Direction convention (flip it here)
Outer ring = plaintext, inner ring = secret code. At key 3 the inner **D** sits under the outer **A**, so A→D and `HELLO` → `KHOOR`. For the picture to agree with that mapping, the inner ring has to turn **counter-clockwise** to raise the key (turning the inner ring clockwise puts inner A under outer D, i.e. the reverse mapping).

This differs from the original "clockwise = +key" assumption, which can't match `encrypt("HELLO, WORLD", 3) == "KHOOR, ZRUOG"` visually. If your printed ring behaves the other way, edit the single constant at the top of `ring_widget.py`:

```python
CLOCKWISE_RAISES_KEY = False   # set True to make clockwise raise the key
```

Flipping it changes only which way you turn; check it against your physical ring.

## Sounds and tuning
MP3s live in `sounds/`: `wheel_spin.mp3` (Spin), `ploep_dial_click.mp3` (letter clicks), `cartoon-sound-single-boing.mp3` (?), `cartoon_blink.mp3` (Reset). Playback uses Qt's Windows media backend (set in `ring_widget.py`) because the default FFmpeg backend hangs at the end of the spin MP3.
Spin timing is set at the top of `ring_widget.py`: `SPIN_MS`, `WINDUP_MS`, `WINDUP_STEPS`.

## Build the .exe
Run **build_exe.bat** → `dist\TAGCypher.exe` (sounds, parchment image and icon are bundled). Then run `powershell -ExecutionPolicy Bypass -File make_shortcut.ps1` to add a desktop shortcut.
The icon (`tag_cypher.ico`) is generated by `make_icon.py`.

## Files
`tag_cypher.py` (window), `ring_widget.py` (ring, spin, sounds), `preview.py` (parchment preview and printing), `worksheet.py` (worksheet dialog), `print_layout.py` (pure layout maths), `cipher.py` (pure functions), `tests/` (including `tests/vectors.json`, shared with the website's `website/cipher.js`, `website/print_layout.js`). See `CLAUDE.md` for the app/website parity rule.
The Email and main-window Print code is still in `tag_cypher.py` but no longer has buttons.
