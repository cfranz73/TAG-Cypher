"""Preview of the Secret Code on a background picture, with font / size / colour / background / orientation choices and printing."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QPageLayout, QPainter, QPen, QPixmap, QTransform,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QDialog, QFontComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox,
    QToolButton, QVBoxLayout, QWidget,
)

import backgrounds
import theme

SHORT_SIDE = 612.0  # the page's short side is laid out as 612 units; font sizes are in these units
MARGIN_X, MARGIN_Y = 95.0, 105.0
CONTROL_H = 34      # every button / box in the Preview window is this tall

KEY_FONT = "Comic Sans MS"  # the Secret Key line is always Comic Sans

DIALOG_STYLE = f"""
QPushButton#pv, QToolButton#pv {{ min-height: {CONTROL_H}px; max-height: {CONTROL_H}px; padding: 0 14px; font-size: 11pt;
    font-weight: 700; border-radius: 10px; border: none; color: white; background: #3a2060; }}
QPushButton#pv:hover, QToolButton#pv:hover {{ background: #55308a; }}
QPushButton#pv:checked, QToolButton#pv:checked {{ background: #d28bff; }}
QPushButton#pv[primary="true"] {{ background: #7b2fd0; }}
QPushButton#pv[primary="true"]:hover {{ background: #9a4cf0; }}
QToolButton#pv {{ padding: 0 10px; }}
"""

_pixmaps = {}


def load_bg(path: str, landscape: bool = False) -> QPixmap:
    key = (path, landscape)
    if key not in _pixmaps:
        pm = QPixmap(path)
        if landscape and not pm.isNull():
            pm = pm.transformed(QTransform().rotate(90), Qt.SmoothTransformation)
        _pixmaps[key] = pm
    return _pixmaps[key]


def page_size(bg: QPixmap):
    """(width, height) of the page in layout units; the short side is always SHORT_SIDE."""
    if bg.isNull():
        return SHORT_SIDE, SHORT_SIDE * 1.25
    if bg.width() <= bg.height():
        return SHORT_SIDE, SHORT_SIDE * bg.height() / bg.width()
    return SHORT_SIDE * bg.width() / bg.height(), SHORT_SIDE


def paint_scroll(p: QPainter, bg: QPixmap, code: str, key_line: str, family: str, size: float, color: QColor):
    """Paint the page into (0,0)-page_size(bg) logical units."""
    key_line = key_line.replace(" (", "\n(")  # the explanation goes on its own line
    pw, ph = page_size(bg)
    if bg.isNull():
        p.fillRect(QRectF(0, 0, pw, ph), QColor("#f0d9a0"))
    else:
        p.drawPixmap(QRectF(0, 0, pw, ph), bg, QRectF(bg.rect()))
    area = QRectF(MARGIN_X, MARGIN_Y, pw - 2 * MARGIN_X, ph - 2 * MARGIN_Y)
    flags = int(Qt.AlignCenter | Qt.TextWordWrap)
    p.setPen(color)

    def layout(sz):
        f1 = QFont(family)
        f1.setPixelSize(max(4, int(sz)))
        f1.setBold(True)
        f2 = QFont(KEY_FONT)
        f2.setPixelSize(max(4, int(sz * 0.45)))
        p.setFont(f1)
        b1 = p.boundingRect(QRectF(0, 0, area.width(), 10000), flags, code)
        p.setFont(f2)
        b2 = p.boundingRect(QRectF(0, 0, area.width(), 10000), flags, key_line)
        return f1, f2, b1.height(), b2.height()

    sz = size
    f1, f2, h1, h2 = layout(sz)
    gap = sz * 0.5
    while h1 + gap + h2 > area.height() and sz > 8:  # shrink to fit the page
        sz -= 2
        f1, f2, h1, h2 = layout(sz)
        gap = sz * 0.5
    top = area.top() + (area.height() - (h1 + gap + h2)) / 2
    p.setFont(f1)
    p.drawText(QRectF(area.left(), top, area.width(), h1), flags, code)
    p.setFont(f2)
    p.drawText(QRectF(area.left(), top + h1 + gap, area.width(), h2), flags, key_line)


def orientation_icon(landscape: bool) -> QIcon:
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#ffffff"), 3.5))
    p.setBrush(Qt.NoBrush)
    r = QRectF(5, 12, 38, 24) if landscape else QRectF(12, 5, 24, 38)
    p.drawRoundedRect(r, 4, 4)
    p.end()
    return QIcon(pm)


class ScrollView(QWidget):
    def __init__(self):
        super().__init__()
        self.code = self.key_line = ""
        self.bg = QPixmap()
        self.family, self.size, self.color = "Georgia", 36, QColor("#3b1f0a")
        self.setMinimumSize(320, 320)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        pw, ph = page_size(self.bg)
        s = min(self.width() / pw, self.height() / ph)
        p.translate((self.width() - pw * s) / 2, (self.height() - ph * s) / 2)
        p.scale(s, s)
        paint_scroll(p, self.bg, self.code, self.key_line, self.family, self.size, self.color)


class PreviewDialog(QDialog):
    def __init__(self, parent, code, key_line, settings):
        super().__init__(parent)
        self.setWindowTitle("Preview")
        self.resize(940, 900)
        self.setStyleSheet(theme.style(DIALOG_STYLE))
        self.view = ScrollView()
        self.view.code, self.view.key_line = code, key_line
        self.landscape = bool(settings.get("preview_landscape", False))

        families = set(QFontDatabase.families())
        fam = settings.get("preview_font")
        if fam not in families:
            fam = next((f for f in ("Segoe Script", "Lucida Handwriting", "Georgia", "Times New Roman") if f in families),
                       next(iter(families), "Arial"))
        self.view.family = fam
        self.view.size = int(settings.get("preview_size", 36))
        self.view.color = QColor(settings.get("preview_color", "#3b1f0a"))

        self.font_box = QFontComboBox()
        self.font_box.setCurrentFont(QFont(fam))
        self.font_box.setToolTip("Pick any font on your computer")
        self.size_box = QSpinBox()
        self.size_box.setRange(10, 120)
        self.size_box.setValue(self.view.size)
        self.size_box.setToolTip("How big the letters are")
        self.color_btn = QPushButton("Color")
        self.color_btn.setObjectName("pv")
        self.color_btn.setToolTip("Pick the color of the letters")
        self._paint_swatch()

        # Background list: every art/output_###.png (the list is built from the art folder each time it opens)
        self.bg_box = QComboBox()
        self.bg_box.setIconSize(QSize(24, 30))
        self.bg_box.setMinimumWidth(180)
        self.bg_box.setToolTip("Pick a background picture")
        for num, name, path in backgrounds.list_backgrounds():
            pm = load_bg(path)
            icon = QIcon(pm.scaledToWidth(68, Qt.SmoothTransformation)) if not pm.isNull() else QIcon()
            self.bg_box.addItem(icon, f"Background {num}", (name, path))
        self.bg_box.view().setIconSize(QSize(34, 42))
        up = QToolButton()
        up.setText("▲")
        up.setToolTip("Previous background")
        down = QToolButton()
        down.setText("▼")
        down.setToolTip("Next background")
        for b in (up, down):
            b.setObjectName("pv")
            b.setFocusPolicy(Qt.NoFocus)
        up.clicked.connect(lambda: self._step_bg(-1))
        down.clicked.connect(lambda: self._step_bg(1))
        for w in (self.font_box, self.size_box, self.bg_box):
            w.setFixedHeight(CONTROL_H)
        saved = settings.get("preview_bg")
        idx = next((i for i in range(self.bg_box.count()) if self.bg_box.itemData(i)[0] == saved), 0)
        self.bg_box.setCurrentIndex(idx)

        # Portrait / landscape (icons only)
        self.portrait_btn = QToolButton()
        self.landscape_btn = QToolButton()
        for b, land, tip in ((self.portrait_btn, False, "Portrait (tall page)"), (self.landscape_btn, True, "Landscape (wide page)")):
            b.setObjectName("pv")
            b.setIcon(orientation_icon(land))
            b.setIconSize(QSize(22, 22))
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.NoFocus)
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        grp.addButton(self.portrait_btn)
        grp.addButton(self.landscape_btn)
        (self.landscape_btn if self.landscape else self.portrait_btn).setChecked(True)
        self.landscape_btn.toggled.connect(self._set_orientation)

        printb = QPushButton("Print")
        printb.setObjectName("pv")
        printb.setProperty("primary", True)
        printb.setToolTip("Print this page")
        close = QPushButton("Close")
        close.setObjectName("pv")
        for b in (printb, close):
            b.setFixedWidth(100)
        self._set_bg()

        self.font_box.currentFontChanged.connect(self._changed)
        self.size_box.valueChanged.connect(self._changed)
        self.color_btn.clicked.connect(self._pick_color)
        self.bg_box.currentIndexChanged.connect(self._set_bg)
        printb.clicked.connect(self._print)
        close.clicked.connect(self.accept)

        row = QHBoxLayout()
        for w in (QLabel("Font"), self.font_box, QLabel("Size"), self.size_box, self.color_btn,
                  QLabel("Background"), self.bg_box, up, down):
            row.addWidget(w)
        row.setStretch(1, 1)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.portrait_btn)
        bottom.addWidget(self.landscape_btn)
        bottom.addSpacing(8)
        bottom.addWidget(printb)
        bottom.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addLayout(row)
        lay.addWidget(self.view, 1)
        lay.addLayout(bottom)

    def choices(self) -> dict:
        data = self.bg_box.currentData()
        out = {"preview_font": self.view.family, "preview_size": self.view.size,
               "preview_color": self.view.color.name(), "preview_landscape": self.landscape}
        if data:
            out["preview_bg"] = data[0]
        return out

    def _step_bg(self, d: int):
        n = self.bg_box.count()
        if n:
            self.bg_box.setCurrentIndex((self.bg_box.currentIndex() + d) % n)

    def _set_bg(self, *_):
        data = self.bg_box.currentData()
        self.view.bg = load_bg(data[1], self.landscape) if data else QPixmap()
        self.view.update()

    def _set_orientation(self, landscape: bool):
        self.landscape = landscape
        self._set_bg()

    def _paint_swatch(self):
        c = self.view.color
        fg = "#000000" if c.lightness() > 128 else "#ffffff"
        self.color_btn.setStyleSheet(f"QPushButton#pv {{ background: {c.name()}; color: {fg}; }}")

    def _changed(self, *_):
        self.view.family = self.font_box.currentFont().family()
        self.view.size = self.size_box.value()
        self.view.update()

    def _pick_color(self):
        c = QColorDialog.getColor(self.view.color, self, "Pick a color")
        if c.isValid():
            self.view.color = c
            self._paint_swatch()
            self.view.update()

    def _print(self):
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageOrientation(QPageLayout.Landscape if self.landscape else QPageLayout.Portrait)
        if QPrintDialog(printer, self).exec() != QPrintDialog.Accepted:
            return
        self.print_to(printer)

    def print_to(self, printer):
        p = QPainter(printer)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        page = printer.pageRect(QPrinter.DevicePixel)
        v = self.view
        pw, ph = page_size(v.bg)
        s = min(page.width() / pw, page.height() / ph)
        p.translate(page.left() + (page.width() - pw * s) / 2, page.top() + (page.height() - ph * s) / 2)
        p.scale(s, s)
        paint_scroll(p, v.bg, v.code, v.key_line, v.family, v.size, v.color)
        p.end()
