"""Theme colour: re-tints the app's purple look to the colour the user picks (hue and saturation; lightness stays,
so the dark background and readable text are kept)."""
import re

from PySide6.QtGui import QColor

DEFAULT_THEME = "#b44cff"   # the original purple (the ring letters)

_dh = 0.0     # hue shift, 0..1
_sat = 1.0    # saturation scale
_theme = DEFAULT_THEME

_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def set_theme(hex_color: str):
    """Choose the theme colour. Returns the colour actually used."""
    global _dh, _sat, _theme
    c, ref = QColor(hex_color), QColor(DEFAULT_THEME)
    if not c.isValid():
        c = ref
    _theme = c.name()
    ch, cs, _, _ = c.getHslF()
    rh, rs, _, _ = ref.getHslF()
    _dh = 0.0 if ch < 0 else (ch - rh) % 1.0   # grey (no hue): keep the hue, drop the saturation
    _sat = max(0.0, min(1.0, cs / rs)) if rs else 1.0
    return _theme


def current() -> str:
    return _theme


def qcolor(hex_color: str, alpha: float = 1.0) -> QColor:
    """A colour from the original palette, re-tinted for the current theme."""
    c = QColor(hex_color)
    h, s, l, _ = c.getHslF()
    if h >= 0 and (_dh or _sat != 1.0):
        c.setHslF((h + _dh) % 1.0, max(0.0, min(1.0, s * _sat)), l, alpha)
    elif _sat != 1.0:
        c.setHslF(0.0, 0.0, l, alpha)
    c.setAlphaF(alpha)
    return c


def hex_of(hex_color: str) -> str:
    return qcolor(hex_color).name()


def style(sheet: str) -> str:
    """Re-tint every #rrggbb colour in a stylesheet."""
    if not _dh and _sat == 1.0:
        return sheet
    return _HEX.sub(lambda m: hex_of(m.group(0)), sheet)
