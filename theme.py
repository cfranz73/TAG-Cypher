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


# ---- spin boxes: explicit, stacked up/down buttons so the arrow you see is exactly the area you click -------------------
def spin_style(border="#8a3fc4", arrow="#e9d8ff", height=30) -> str:
    """Stylesheet for QSpinBox / QDoubleSpinBox with two stacked buttons; writes the small arrow pictures it needs."""
    import hashlib
    import os
    import tempfile

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QPainter, QPixmap, QPolygonF

    col = qcolor(arrow)
    folder = os.path.join(tempfile.gettempdir(), "tagcypher_arrows_" + hashlib.md5(col.name().encode()).hexdigest()[:8])
    os.makedirs(folder, exist_ok=True)
    for name, pts in (("up", ((1, 8), (6, 2), (11, 8))), ("down", ((1, 2), (6, 8), (11, 2)))):
        path = os.path.join(folder, name + ".png")
        if not os.path.exists(path):
            pm = QPixmap(12, 10)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(*pt) for pt in pts]))
            p.end()
            pm.save(path, "PNG")
    f = folder.replace("\\", "/")
    half = max(8, height // 2)
    return f"""
QSpinBox, QDoubleSpinBox {{ padding-right: 30px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right;
    width: 28px; height: {half}px; border-left: 1px solid {border}; border-bottom: 1px solid {border}; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
    width: 28px; height: {half}px; border-left: 1px solid {border}; }}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover
    {{ background: {qcolor("#55308a").name()}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({f}/up.png); width: 12px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({f}/down.png); width: 12px; height: 10px; }}
"""
