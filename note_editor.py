"""The Personal Note box: a small word processor (font, size, bold, italic, underline, colours, alignment, pictures)."""
import os

from PySide6.QtCore import QMimeData, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor, QFont, QGuiApplication, QIcon, QImage, QPainter, QPen, QPixmap, QTextCharFormat,
)
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QFileDialog, QFontComboBox, QHBoxLayout, QSpinBox, QTextEdit, QToolButton,
    QVBoxLayout, QWidget,
)

BTN = 30            # toolbar control height
NORMAL_WEIGHT = 600   # the same weight as the other text boxes
BOLD_WEIGHT = 800
MAX_PICTURE_W = 320


def _icon(draw) -> QIcon:
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    draw(p)
    p.end()
    return QIcon(pm)


def align_icon(kind: str) -> QIcon:
    def draw(p):
        p.setPen(QPen(QColor("#ffffff"), 4, Qt.SolidLine, Qt.RoundCap))
        for i, w in enumerate((34, 22, 34, 22)):
            y = 10 + i * 9
            x = {"left": 7, "center": 24 - w / 2, "right": 41 - w}[kind]
            p.drawLine(int(x), y, int(x + w), y)
    return _icon(draw)


def color_icon(letter: str, color: QColor) -> QIcon:
    def draw(p):
        f = QFont("Segoe UI", 10, QFont.Black)
        f.setPixelSize(30)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, 0, 48, 38), Qt.AlignCenter, letter)
        p.fillRect(QRectF(8, 38, 32, 7), color)
    return _icon(draw)


def picture_icon() -> QIcon:
    def draw(p):
        p.setPen(QPen(QColor("#ffffff"), 3.5))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(6, 9, 36, 30), 4, 4)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(13, 15, 7, 7))
        p.drawPolygon([QPointF(*pt) for pt in ((9, 36), (21, 24), (28, 31), (34, 26), (40, 36))])
    return _icon(draw)


class NoteEditor(QWidget):
    """Formatting toolbar + rich-text box."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.edit = QTextEdit()
        self.edit.setAcceptRichText(True)
        self.edit.setTabChangesFocus(True)
        self.edit.setPlaceholderText("Hello my friend, here is where you can type a note.")
        self.text_color = QColor("#d9b3ff")   # the same colour as the other boxes
        self.mark_color = QColor("#fff176")

        self.font_box = QFontComboBox()
        self.font_box.setToolTip("Font")
        self.font_box.setMaximumWidth(150)
        self.size_box = QSpinBox()
        self.size_box.setRange(8, 72)
        self.size_box.setValue(16)
        self.size_box.setToolTip("Size")
        self.size_box.setSuffix(" pt")
        for w in (self.font_box, self.size_box):
            w.setFixedHeight(BTN)

        self.bold = self._tool("B", "Bold", True)
        self.italic = self._tool("I", "Italic", True)
        self.underline = self._tool("U", "Underline", True)
        self.strike = self._tool("S", "Strikethrough", True)
        for b, st in ((self.bold, "font-weight: 900;"), (self.italic, "font-style: italic;"),
                      (self.underline, "text-decoration: underline;"), (self.strike, "text-decoration: line-through;")):
            b.setStyleSheet(f"QToolButton#nt {{ {st} font-size: 12pt; }}")

        self.color_btn = self._tool("", "Text color")
        self.mark_btn = self._tool("", "Highlight color")
        self._paint_color_icons()

        self.align = {}
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        for kind, flag, tip in (("left", Qt.AlignLeft, "Align left"), ("center", Qt.AlignHCenter, "Center"),
                                ("right", Qt.AlignRight, "Align right")):
            b = self._tool("", tip, True)
            b.setIcon(align_icon(kind))
            b.setIconSize(QSize(18, 18))
            grp.addButton(b)
            self.align[flag] = b
            b.clicked.connect(lambda _=False, f=flag: self.edit.setAlignment(f))
        self.align[Qt.AlignLeft].setChecked(True)

        self.pic_btn = self._tool("", "Add a picture")
        self.pic_btn.setIcon(picture_icon())
        self.pic_btn.setIconSize(QSize(18, 18))

        bar = QHBoxLayout()
        bar.setSpacing(3)
        bar.setContentsMargins(0, 0, 0, 0)
        for w in (self.font_box, self.size_box, self.bold, self.italic, self.underline, self.strike, self.color_btn,
                  self.mark_btn, *self.align.values(), self.pic_btn):
            bar.addWidget(w)
        bar.addStretch()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(bar)
        lay.addWidget(self.edit, 1)

        self.font_box.currentFontChanged.connect(lambda f: self._merge(font_family=f.family()))
        self.size_box.valueChanged.connect(lambda v: self._merge(size=v))
        self.bold.clicked.connect(lambda on: self._merge(weight=BOLD_WEIGHT if on else NORMAL_WEIGHT))
        self.italic.clicked.connect(lambda on: self._merge(italic=on))
        self.underline.clicked.connect(lambda on: self._merge(underline=on))
        self.strike.clicked.connect(lambda on: self._merge(strike=on))
        self.color_btn.clicked.connect(self._pick_text_color)
        self.mark_btn.clicked.connect(self._pick_mark_color)
        self.pic_btn.clicked.connect(self._add_picture)
        self.edit.currentCharFormatChanged.connect(self._sync)
        self.edit.cursorPositionChanged.connect(self._sync_align)

    # ---- toolbar helpers
    def _tool(self, text, tip, checkable=False) -> QToolButton:
        b = QToolButton()
        b.setObjectName("nt")
        b.setText(text)
        b.setToolTip(tip)
        b.setCheckable(checkable)
        b.setFocusPolicy(Qt.NoFocus)
        b.setFixedSize(BTN, BTN)
        return b

    def _paint_color_icons(self):
        self.color_btn.setIcon(color_icon("A", self.text_color))
        self.mark_btn.setIcon(color_icon("ab", self.mark_color))
        for b in (self.color_btn, self.mark_btn):
            b.setIconSize(QSize(20, 20))

    def _merge(self, font_family=None, size=None, weight=None, italic=None, underline=None, strike=None,
               color=None, background=None):
        fmt = QTextCharFormat()
        if font_family is not None:
            fmt.setFontFamily(font_family)
        if size is not None:
            fmt.setFontPointSize(size)
        if weight is not None:
            fmt.setFontWeight(weight)
        if italic is not None:
            fmt.setFontItalic(italic)
        if underline is not None:
            fmt.setFontUnderline(underline)
        if strike is not None:
            fmt.setFontStrikeOut(strike)
        if color is not None:
            fmt.setForeground(color)
        if background is not None:
            fmt.setBackground(background)
        self.edit.mergeCurrentCharFormat(fmt)
        self.edit.setFocus()

    def _pick_text_color(self):
        c = QColorDialog.getColor(self.text_color, self, "Text color")
        if c.isValid():
            self.text_color = c
            self._paint_color_icons()
            self._merge(color=c)

    def _pick_mark_color(self):
        c = QColorDialog.getColor(self.mark_color, self, "Highlight color")
        if c.isValid():
            self.mark_color = c
            self._paint_color_icons()
            self._merge(background=c)

    def _add_picture(self):
        path, _ = QFileDialog.getOpenFileName(self, "Add a picture", "", "Pictures (*.png *.jpg *.jpeg *.gif *.bmp *.webp)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            return
        if img.width() > MAX_PICTURE_W:
            img = img.scaledToWidth(MAX_PICTURE_W, Qt.SmoothTransformation)
        self.edit.textCursor().insertImage(img, os.path.basename(path))
        self.edit.setFocus()

    def _sync(self, fmt: QTextCharFormat):
        """Show the formatting at the cursor in the toolbar."""
        widgets = (self.font_box, self.size_box, self.bold, self.italic, self.underline, self.strike)
        for w in widgets:
            w.blockSignals(True)
        fam = fmt.font().family()
        if fam:
            self.font_box.setCurrentFont(QFont(fam))
        if fmt.fontPointSize() > 0:
            self.size_box.setValue(int(round(fmt.fontPointSize())))
        self.bold.setChecked(fmt.fontWeight() >= 700)
        self.italic.setChecked(fmt.fontItalic())
        self.underline.setChecked(fmt.fontUnderline())
        self.strike.setChecked(fmt.fontStrikeOut())
        for w in widgets:
            w.blockSignals(False)

    def _sync_align(self):
        a = self.edit.alignment()
        for flag, b in self.align.items():
            if a & flag:
                b.setChecked(True)
                return

    # ---- content
    def html(self) -> str:
        return "" if self.edit.document().isEmpty() else self.edit.toHtml()

    def setHtml(self, html: str):
        self.edit.setHtml(html)

    def clear(self):
        self.edit.clear()
        self.edit.setCurrentCharFormat(QTextCharFormat())

    def copy_rich(self):
        """Copy the message with its styling (and as plain text for programs that can't show styling)."""
        md = QMimeData()
        md.setHtml(self.edit.toHtml())
        md.setText(self.edit.toPlainText())
        QGuiApplication.clipboard().setMimeData(md)
