"""The Preview: the Secret Code on a background picture with an answer line under every letter, and the only print window.

Every option lives here: font, letter colour, background picture, paper size and orientation, size, margins, answer lines,
the plain message, saved settings, a paper scan (preview only), Print and Save as PDF. The preview widget, the real print and
the PDF all go through worksheet.paint_worksheet, so they cannot drift apart.
"""
from PySide6.QtCore import QMarginsF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QImage, QPageLayout, QPageSize, QPainter, QPen, QPixmap, QTransform
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewWidget
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFontComboBox, QGridLayout, QHBoxLayout,
    QInputDialog, QLabel, QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QToolButton, QVBoxLayout, QWidget,
)

import backgrounds
import print_layout as L
import theme
import worksheet as W

CONTROL_H = 34      # every button / box in the Preview window is this tall

DIALOG_STYLE = f"""
QPushButton#pv, QToolButton#pv {{ min-height: {CONTROL_H}px; max-height: {CONTROL_H}px; padding: 0 14px; font-size: 11pt;
    font-weight: 700; border-radius: 10px; border: none; color: white; background: #3a2060; }}
QPushButton#pv:hover, QToolButton#pv:hover {{ background: #55308a; }}
QPushButton#pv:checked, QToolButton#pv:checked {{ background: #d28bff; }}
QPushButton#pv[primary="true"] {{ background: #7b2fd0; }}
QPushButton#pv[primary="true"]:hover {{ background: #9a4cf0; }}
QToolButton#pv {{ padding: 0 10px; }}
QLabel {{ font-size: 11pt; }}
QSlider::groove:horizontal {{ height: 6px; background: #3a2060; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: #b44cff; width: 18px; margin: -6px 0; border-radius: 9px; }}
QDoubleSpinBox, QSpinBox, QComboBox {{ background: #0b0910; color: #e9d8ff; border: 2px solid #8a3fc4;
    border-radius: 8px; padding: 0 6px; font-size: 11pt; }}
QScrollArea {{ border: none; }}
"""

_pixmaps = {}


def load_bg(path: str, landscape: bool = False) -> QPixmap:
    """A background picture, turned on its side for a landscape page."""
    key = (path, landscape)
    if key not in _pixmaps:
        pm = QPixmap(path)
        if landscape and not pm.isNull():
            pm = pm.transformed(QTransform().rotate(90), Qt.SmoothTransformation)
        _pixmaps[key] = pm
    return _pixmaps[key]


def orientation_icon(landscape: bool) -> QIcon:
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#ffffff"), 3.5))
    p.setBrush(Qt.NoBrush)
    from PySide6.QtCore import QRectF
    p.drawRoundedRect(QRectF(5, 12, 38, 24) if landscape else QRectF(12, 5, 24, 38), 4, 4)
    p.end()
    return QIcon(pm)


def _plain_icon() -> QIcon:
    pm = QPixmap(68, 84)
    pm.fill(QColor("#ffffff"))
    return QIcon(pm)


class PreviewDialog(QDialog):
    def __init__(self, parent, code: str, plain: str, key_line: str, settings: dict, note_doc=None):
        super().__init__(parent)
        self.setWindowTitle("Preview")
        self.resize(1320, 880)
        self.setStyleSheet(theme.style(DIALOG_STYLE) + theme.spin_style(height=CONTROL_H - 4))
        self.code, self.plain, self.key_line = code, plain, key_line
        self.note_doc = note_doc            # a copy of the Personal Note (QTextDocument) or None
        ws = settings.get("worksheet", {})
        self.presets = dict(ws.get("presets", {}))
        self.last_preset = ws.get("last_preset", "")
        self.scan = QImage()
        self._landscape = bool(settings.get("preview_landscape", False))
        self._color = QColor(settings.get("preview_color", "#3b1f0a"))

        # ---- look: font, letter colour, background picture
        families = set(QFontDatabase.families())
        fam = settings.get("preview_font")
        if fam not in families:
            fam = W.mono_family()
        self.font_box = QFontComboBox()
        self.font_box.setCurrentFont(QFont(fam))
        self.font_box.setToolTip("Pick any font on your computer (a plain, even font like Consolas lines up best)")
        self.color_btn = QPushButton("Color")
        self.color_btn.setObjectName("pv")
        self.color_btn.setToolTip("Pick the color of the letters and lines")
        self._paint_swatch()

        # the list is built from the art folder each time the window opens: art/output_###.png
        self.bg_box = QComboBox()
        self.bg_box.setIconSize(QSize(24, 30))
        self.bg_box.setMinimumWidth(150)
        self.bg_box.setToolTip("Pick a background picture")
        self.bg_box.addItem(_plain_icon(), "No background", ("", ""))
        for num, name, path in backgrounds.list_backgrounds():
            pm = load_bg(path)
            icon = QIcon(pm.scaledToWidth(68, Qt.SmoothTransformation)) if not pm.isNull() else QIcon()
            self.bg_box.addItem(icon, f"Background {num}", (name, path))
        self.bg_box.view().setIconSize(QSize(34, 42))
        up, down = QToolButton(), QToolButton()
        up.setText("▲")
        up.setToolTip("Previous background")
        down.setText("▼")
        down.setToolTip("Next background")
        for b in (up, down):
            b.setObjectName("pv")
            b.setFocusPolicy(Qt.NoFocus)
        up.clicked.connect(lambda: self._step_bg(-1))
        down.clicked.connect(lambda: self._step_bg(1))
        saved = settings.get("preview_bg")
        if saved is None:
            idx = 1 if self.bg_box.count() > 1 else 0          # first run: the first picture
        else:
            idx = next((i for i in range(self.bg_box.count()) if self.bg_box.itemData(i)[0] == saved), 0)
        self.bg_box.setCurrentIndex(idx)

        # ---- page, size, margins
        self.page_box = QComboBox()
        self.page_box.addItem("Letter", "letter")
        self.page_box.addItem("A4", "a4")
        self.page_box.setCurrentIndex(1 if ws.get("page") == "a4" else 0)
        self.portrait_btn, self.landscape_btn = QToolButton(), QToolButton()
        for b, land, tip in ((self.portrait_btn, False, "Portrait (tall page)"), (self.landscape_btn, True, "Landscape (wide page)")):
            b.setObjectName("pv")
            b.setIcon(orientation_icon(land))
            b.setIconSize(QSize(22, 22))
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.NoFocus)
        (self.landscape_btn if self._landscape else self.portrait_btn).setChecked(True)

        self.scale_slider = QSlider(Qt.Horizontal)
        self.scale_slider.setRange(L.MIN_SCALE, L.MAX_SCALE)
        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(L.MIN_SCALE, L.MAX_SCALE)
        self.scale_spin.setSuffix(" %")
        self.fit_btn = QPushButton("Fit to width")
        self.fit_btn.setObjectName("pv")
        self.fit_btn.setToolTip("Pick the biggest size where your longest line fits on the page")

        self.margins = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        for i, (key, label) in enumerate((("top", "Top"), ("bottom", "Bottom"), ("left", "Left"), ("right", "Right"))):
            sp = QDoubleSpinBox()
            sp.setRange(0.0, 80.0)
            sp.setSingleStep(0.5)
            sp.setDecimals(1)
            sp.setSuffix(" mm")
            sp.setMinimumWidth(130)
            sp.setValue(float(ws.get(key, W.DEFAULTS[key])))
            sp.setFixedHeight(CONTROL_H)
            sp.setToolTip(f"{label} margin: how far the writing starts from the paper edge")
            self.margins[key] = sp
            grid.addWidget(QLabel(label), i, 0)
            grid.addWidget(sp, i, 1)

        self.lines_chk = QCheckBox("Add answer lines")
        self.lines_chk.setChecked(bool(ws.get("add_lines", W.DEFAULTS["add_lines"])))
        self.lines_chk.setToolTip("Draw a line under every letter so you can write the answer")
        self.plain_chk = QCheckBox("Include my Secret Code?")
        self.plain_chk.setChecked(bool(ws.get("include_plain", W.DEFAULTS["include_plain"])))
        self.plain_chk.setToolTip("Also print the readable message under the code (no answer lines)")
        self.note_chk = QCheckBox("Include my personal note")
        has_note = note_doc is not None and not note_doc.isEmpty()
        self.note_chk.setChecked(bool(ws.get("include_note", False)) and has_note)
        self.note_chk.setEnabled(has_note)
        self.note_chk.setToolTip("Print your Personal Note centered at the bottom of the page (inside the margins)"
                                 if has_note else "Type something in the Personal Note box first")

        self.preset_box = QComboBox()
        self.preset_box.setToolTip("Saved size and margins, for example one for each pre-printed paper")
        save_btn, del_btn = QPushButton("Save as…"), QPushButton("Delete")
        for b in (save_btn, del_btn):
            b.setObjectName("pv")
        save_btn.setToolTip("Remember the current size and margins under a name")
        del_btn.setToolTip("Forget the chosen preset")
        scan_btn, scan_clear = QPushButton("Load picture (preview only)…"), QPushButton("Remove")
        for b in (scan_btn, scan_clear):
            b.setObjectName("pv")
        scan_btn.setToolTip("Show a scan of your pre-printed paper under the preview to line things up. It is never printed.")
        print_btn, pdf_btn, close_btn = QPushButton("Print"), QPushButton("Save as PDF"), QPushButton("Close")
        for b in (print_btn, pdf_btn, close_btn):
            b.setObjectName("pv")
        print_btn.setProperty("primary", True)
        print_btn.setToolTip("Print this page")
        for w in (self.font_box, self.page_box, self.scale_spin, self.preset_box, self.bg_box):
            w.setFixedHeight(CONTROL_H)

        # ---- layout: controls on the left (scrolls if the window is short), the page preview on the right
        side = QVBoxLayout()
        side.setSpacing(8)

        def heading(text):
            lab = QLabel(text)
            lab.setStyleSheet("font-weight: 700; color: #c98bff;")
            return lab

        side.addWidget(heading("Look"))
        side.addWidget(self.font_box)
        side.addWidget(self.color_btn)
        row = QHBoxLayout()
        row.addWidget(self.bg_box, 1)
        row.addWidget(up)
        row.addWidget(down)
        side.addLayout(row)
        side.addWidget(heading("Page"))
        row = QHBoxLayout()
        row.addWidget(self.page_box, 1)
        row.addWidget(self.portrait_btn)
        row.addWidget(self.landscape_btn)
        side.addLayout(row)
        side.addWidget(heading("Size"))
        row = QHBoxLayout()
        row.addWidget(self.scale_slider, 1)
        row.addWidget(self.scale_spin)
        side.addLayout(row)
        side.addWidget(self.fit_btn)
        side.addWidget(heading("Margins"))
        side.addLayout(grid)
        side.addWidget(self.lines_chk)
        side.addWidget(self.plain_chk)
        side.addWidget(self.note_chk)
        side.addWidget(heading("Saved settings"))
        side.addWidget(self.preset_box)
        row = QHBoxLayout()
        row.addWidget(save_btn)
        row.addWidget(del_btn)
        side.addLayout(row)
        side.addWidget(heading("Paper picture"))
        side.addWidget(scan_btn)
        side.addWidget(scan_clear)
        side.addStretch()
        side_w = QWidget()
        side_w.setLayout(side)
        scroll = QScrollArea()
        scroll.setWidget(side_w)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFixedWidth(max(420, side_w.sizeHint().width() + scroll.verticalScrollBar().sizeHint().width() + 24))   # wide enough for every option
        # tall enough to show every option without scrolling when the screen allows it
        screen = self.screen() or QGuiApplication.primaryScreen()
        need = side_w.sizeHint().height() + 3 * (CONTROL_H + 10) + 60
        self.resize(1320, max(700, min(need, screen.availableGeometry().height() - 40)))
        left = QVBoxLayout()
        left.addWidget(scroll, 1)
        left.addWidget(print_btn)
        left.addWidget(pdf_btn)
        left.addWidget(close_btn)

        self.printer = QPrinter(QPrinter.ScreenResolution)
        W.configure_printer(self.printer, self.page_box.currentData(), self._landscape)
        self.preview = QPrintPreviewWidget(self.printer)
        self.preview.paintRequested.connect(lambda pr: self._paint(pr, preview=True))
        lay = QHBoxLayout(self)
        lay.addLayout(left)
        lay.addWidget(self.preview, 1)

        # ---- starting values and wiring
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(90)
        self.timer.timeout.connect(self._update_preview)
        self._set_scale(int(ws.get("scale", W.DEFAULTS["scale"])))
        self._refresh_presets(self.last_preset)
        self.scale_slider.valueChanged.connect(self._set_scale)
        self.scale_spin.valueChanged.connect(self._set_scale)
        for sp in self.margins.values():
            sp.valueChanged.connect(self._changed)
        self.font_box.currentFontChanged.connect(self._changed)
        self.bg_box.currentIndexChanged.connect(self._changed)
        self.page_box.currentIndexChanged.connect(self._changed)
        self.landscape_btn.toggled.connect(self._orientation_changed)
        self.lines_chk.toggled.connect(self._changed)
        self.plain_chk.toggled.connect(self._changed)
        self.note_chk.toggled.connect(self._changed)
        self.color_btn.clicked.connect(self._pick_color)
        self.fit_btn.clicked.connect(self.fit_to_width)
        self.preset_box.activated.connect(self._preset_chosen)
        save_btn.clicked.connect(self._save_preset)
        del_btn.clicked.connect(self._delete_preset)
        scan_btn.clicked.connect(self._load_scan)
        scan_clear.clicked.connect(self._clear_scan)
        print_btn.clicked.connect(self.print_now)
        pdf_btn.clicked.connect(self.save_pdf)
        close_btn.clicked.connect(self.accept)
        QTimer.singleShot(0, self._first_show)

    # ---- state
    def landscape(self) -> bool:
        return self.landscape_btn.isChecked()

    def params(self) -> dict:
        data = self.bg_box.currentData()
        bg = load_bg(data[1], self.landscape()) if data and data[1] else None
        return {"add_lines": self.lines_chk.isChecked(), "include_plain": self.plain_chk.isChecked(),
                "include_note": self.note_chk.isChecked(), "note_doc": self.note_doc,
                "scale": self.scale_spin.value(), "top": self.margins["top"].value(), "bottom": self.margins["bottom"].value(),
                "left": self.margins["left"].value(), "right": self.margins["right"].value(),
                "page": self.page_box.currentData(), "landscape": self.landscape(),
                "font": self.font_box.currentFont().family(), "color": self._color.name(), "bg": bg}

    def choices(self) -> dict:
        p = self.params()
        data = self.bg_box.currentData()
        return {"preview_font": p["font"], "preview_color": p["color"], "preview_landscape": p["landscape"],
                "preview_bg": data[0] if data else "",
                "worksheet": {**{k: p[k] for k in ("add_lines", "include_plain", "include_note", "scale", "top", "bottom", "left", "right", "page")},
                              "presets": self.presets, "last_preset": self.last_preset}}

    # ---- painting (one path for preview, print and PDF)
    def _paint(self, printer: QPrinter, preview: bool = False):
        W.paint_worksheet(printer, self.code, self.plain, self.key_line, self.params(), self.scan if preview else None)

    def _first_show(self):
        self.preview.fitToWidth()
        self.preview.updatePreview()

    def _update_preview(self):
        W.configure_printer(self.printer, self.page_box.currentData(), self.landscape())
        self.preview.updatePreview()

    def _changed(self, *_):
        self.timer.start()

    def _orientation_changed(self, *_):
        self._changed()

    # ---- look
    def _paint_swatch(self):
        c = self._color
        fg = "#000000" if c.lightness() > 128 else "#ffffff"
        self.color_btn.setStyleSheet(f"QPushButton#pv {{ background: {c.name()}; color: {fg}; }}")

    def _pick_color(self):
        c = QColorDialog.getColor(self._color, self, "Pick a color")
        if c.isValid():
            self._color = c
            self._paint_swatch()
            self._changed()

    def _step_bg(self, d: int):
        n = self.bg_box.count()
        if n:
            self.bg_box.setCurrentIndex((self.bg_box.currentIndex() + d) % n)

    # ---- scale
    def _set_scale(self, v: int):
        v = max(L.MIN_SCALE, min(L.MAX_SCALE, int(v)))
        for w in (self.scale_slider, self.scale_spin):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._changed()

    def fit_to_width(self):
        wr, cr = W.font_ratios(self.params()["font"])
        p = self.params()
        pw, _ = L.printable(p["page"], p["landscape"], p["top"], p["bottom"], p["left"], p["right"])
        self._set_scale(L.fit_scale(L.longest_line(self.code), pw, L.metrics(100, wr, cr)["cell_w"]))

    # ---- presets (scale and margins)
    def _refresh_presets(self, select: str = ""):
        self.preset_box.blockSignals(True)
        self.preset_box.clear()
        self.preset_box.addItem("(my settings)", "")
        for name in sorted(self.presets):
            self.preset_box.addItem(name, name)
        idx = self.preset_box.findData(select)
        self.preset_box.setCurrentIndex(idx if idx >= 0 else 0)
        self.preset_box.blockSignals(False)

    def _preset_chosen(self, *_):
        name = self.preset_box.currentData() or ""
        self.last_preset = name
        pr = self.presets.get(name)
        if not pr:
            return
        for key in ("top", "bottom", "left", "right"):
            self.margins[key].blockSignals(True)
            self.margins[key].setValue(float(pr.get(key, W.DEFAULTS[key])))
            self.margins[key].blockSignals(False)
        self._set_scale(int(pr.get("scale", 100)))

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "Save settings", "Name (for example Space paper):")
        name = name.strip()
        if not ok or not name:
            return
        p = self.params()
        self.presets[name] = {k: p[k] for k in ("scale", "top", "bottom", "left", "right")}
        self.last_preset = name
        self._refresh_presets(name)

    def _delete_preset(self):
        name = self.preset_box.currentData()
        if name and name in self.presets:
            del self.presets[name]
            self.last_preset = ""
            self._refresh_presets("")

    # ---- paper picture (preview only)
    def _load_scan(self):
        path, _ = QFileDialog.getOpenFileName(self, "Paper picture", "", "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.scan = QImage(path)
            self._changed()

    def _clear_scan(self):
        self.scan = QImage()
        self._changed()

    # ---- output
    def _job_printer(self, fmt=QPrinter.HighResolution) -> QPrinter:
        pr = QPrinter(fmt)
        W.configure_printer(pr, self.page_box.currentData(), self.landscape())
        return pr

    def print_now(self):
        pr = self._job_printer()
        if QPrintDialog(pr, self).exec() != QPrintDialog.Accepted:
            return
        # the user may have picked another paper size or orientation in the print window: follow it
        size = pr.pageLayout().pageSize().id()
        self.page_box.setCurrentIndex(self.page_box.findData("a4" if size == QPageSize.PageSizeId.A4 else "letter"))
        (self.landscape_btn if pr.pageLayout().orientation() == QPageLayout.Landscape else self.portrait_btn).setChecked(True)
        pr.setFullPage(True)
        pr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
        self._paint(pr)

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save as PDF", "TAG Cypher worksheet.pdf", "PDF (*.pdf)")
        if not path:
            return
        pr = self._job_printer()
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(path)
        self._paint(pr)
        QMessageBox.information(self, "Saved", f"Saved your worksheet:\n{path}")
