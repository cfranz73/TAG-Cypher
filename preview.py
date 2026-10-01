"""Preview of the Secret Code on parchment, with font / size / colour choices and printing."""
import os
import sys

from PySide6.QtCore import QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QColorDialog, QDialog, QFontComboBox, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

BG_PATH = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "art", "output_1.png")
PAGE_W = 612.0  # the parchment is laid out as if it were 612 units wide; font sizes are in these units
MARGIN_X, MARGIN_Y = 95.0, 105.0

KEY_FONT = "Comic Sans MS"  # the Secret Key line is always Comic Sans

_bg = None


def background() -> QPixmap:
    global _bg
    if _bg is None:
        _bg = QPixmap(BG_PATH)
    return _bg


def page_height() -> float:
    bg = background()
    return PAGE_W * bg.height() / bg.width() if not bg.isNull() else PAGE_W * 1.25


def paint_scroll(p: QPainter, code: str, key_line: str, family: str, size: float, color: QColor):
    """Paint the parchment page into (0,0)-(PAGE_W, page_height()) logical units."""
    h = page_height()
    bg = background()
    if bg.isNull():
        p.fillRect(QRectF(0, 0, PAGE_W, h), QColor("#f0d9a0"))
    else:
        p.drawPixmap(QRectF(0, 0, PAGE_W, h), bg, QRectF(bg.rect()))
    area = QRectF(MARGIN_X, MARGIN_Y, PAGE_W - 2 * MARGIN_X, h - 2 * MARGIN_Y)
    flags = int(Qt.AlignCenter | Qt.TextWordWrap)
    p.setPen(color)

    def layout(sz):
        f1 = QFont(family)
        f1.setPixelSize(max(4, int(sz)))
        f1.setBold(True)
        f2 = QFont(KEY_FONT)
        f2.setPixelSize(max(4, int(sz * 0.45)))
        r1 = QRectF(0, 0, area.width(), 0)
        r2 = QRectF(0, 0, area.width(), 0)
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


class ScrollView(QWidget):
    def __init__(self):
        super().__init__()
        self.code = self.key_line = ""
        self.family, self.size, self.color = "Georgia", 36, QColor("#3b1f0a")
        self.setMinimumSize(320, 400)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        h = page_height()
        s = min(self.width() / PAGE_W, self.height() / h)
        p.translate((self.width() - PAGE_W * s) / 2, (self.height() - h * s) / 2)
        p.scale(s, s)
        paint_scroll(p, self.code, self.key_line, self.family, self.size, self.color)


class PreviewDialog(QDialog):
    def __init__(self, parent, code, key_line, settings):
        super().__init__(parent)
        self.setWindowTitle("Preview")
        self.resize(760, 900)
        self.view = ScrollView()
        self.view.code, self.view.key_line = code, key_line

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
        self.color_btn.setToolTip("Pick the color of the letters")
        self._paint_swatch()
        printb = QPushButton("Print")
        printb.setToolTip("Print this page")
        close = QPushButton("Close")
        close.setObjectName("small")

        self.font_box.currentFontChanged.connect(self._changed)
        self.size_box.valueChanged.connect(self._changed)
        self.color_btn.clicked.connect(self._pick_color)
        printb.clicked.connect(self._print)
        close.clicked.connect(self.accept)

        row = QHBoxLayout()
        for w in (QLabel("Font"), self.font_box, QLabel("Size"), self.size_box, self.color_btn):
            row.addWidget(w)
        row.setStretch(1, 1)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(printb)
        bottom.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addLayout(row)
        lay.addWidget(self.view, 1)
        lay.addLayout(bottom)

    def choices(self) -> dict:
        return {"preview_font": self.view.family, "preview_size": self.view.size,
                "preview_color": self.view.color.name()}

    def _paint_swatch(self):
        c = self.view.color
        fg = "#000000" if c.lightness() > 128 else "#ffffff"
        self.color_btn.setStyleSheet(f"QPushButton {{ background: {c.name()}; color: {fg}; }}")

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
        if QPrintDialog(printer, self).exec() != QPrintDialog.Accepted:
            return
        self.print_to(printer)

    def print_to(self, printer):
        p = QPainter(printer)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        page = printer.pageRect(QPrinter.DevicePixel)
        h = page_height()
        s = min(page.width() / PAGE_W, page.height() / h)
        p.translate(page.left() + (page.width() - PAGE_W * s) / 2, page.top() + (page.height() - h * s) / 2)
        p.scale(s, s)
        v = self.view
        paint_scroll(p, v.code, v.key_line, v.family, v.size, v.color)
        p.end()
