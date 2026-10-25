"""Answer-line worksheet: a print dialog with a live print preview.

ONE paint function (paint_worksheet) draws the preview, the real print and the PDF, so the preview cannot drift.
Layout maths lives in print_layout.py (pure, mirrored by website/print_layout.js).
"""
import os

from PySide6.QtCore import QMarginsF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter, QPen
from PySide6.QtPrintSupport import QPrintDialog, QPrinter, QPrintPreviewWidget
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
    QMessageBox, QPushButton, QSlider, QSpinBox, QToolButton, QVBoxLayout, QWidget,
)

import print_layout as L
import theme
from preview import CONTROL_H, DIALOG_STYLE, orientation_icon

U = 100.0   # painter units per millimetre (0.01 mm): whole-number pixel sizes stay precise
DEFAULTS = {"add_lines": True, "include_plain": False, "scale": 100, "top": 12.0, "bottom": 12.0, "left": 12.0,
            "right": 12.0, "page": "letter", "landscape": False}
TITLE = "TAG Cypher Secret Message"
# A pen that differs from a fresh painter's default (black, width 1): the preview records only pen CHANGES and replays them
# with the widget's own default text colour, which is light on our dark theme. Width 2 forces the black to be recorded.
TEXT_PEN = QPen(QColor("#000000"), 2)


def mono_family() -> str:
    """Consolas, then Courier New, then whatever monospace the system has."""
    fams = set(QFontDatabase.families())
    for name in ("Consolas", "Courier New"):
        if name in fams:
            return name
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def font_ratios(family: str):
    """(advance of one character, capital height), both per em, measured from the real font."""
    f = QFont(family)
    f.setPixelSize(1000)
    fm = QFontMetricsF(f)
    cap = fm.capHeight() / 1000.0
    return fm.horizontalAdvance("M") / 1000.0, (cap if cap > 0.2 else 0.7)


def _mm(v: float) -> float:
    return v * U


def paint_worksheet(printer: QPrinter, code: str, plain: str, key_line: str, params: dict, preview_bg: QImage = None) -> dict:
    """Draw every page of the worksheet onto `printer` (a preview, a real printer or a PDF).
    Returns {"pages": n, "lines": [(page, x0_mm, x1_mm, y_mm)]}: every answer line that was drawn (used by the tests)."""
    p = {**DEFAULTS, **params}
    family = mono_family()
    wr, cr = font_ratios(family)
    page, land = p["page"], bool(p["landscape"])
    paper_w, paper_h = L.page_size(page, land)
    m = L.metrics(p["scale"], wr, cr)
    pw, ph = L.printable(page, land, p["top"], p["bottom"], p["left"], p["right"])

    # header (title + key line) is measured with the real fonts so pagination knows how much room page 1 has
    em = m["em"]
    title_font = QFont("Segoe UI")
    title_font.setBold(True)
    title_font.setPixelSize(max(4, int(round(em * 1.15 * U))))
    key_font = QFont("Segoe UI")
    key_font.setPixelSize(max(4, int(round(em * 0.72 * U))))
    wrap = int(Qt.AlignLeft | Qt.TextWordWrap)
    title_h = QFontMetricsF(title_font).boundingRect(QRectF(0, 0, pw * U, 1e7), wrap, TITLE).height()
    key_h = QFontMetricsF(key_font).boundingRect(QRectF(0, 0, pw * U, 1e7), wrap, key_line).height()
    header_h = (title_h + key_h) / U + em * 0.3

    lay = L.build(code, plain, bool(p["include_plain"]), bool(p["add_lines"]), p["scale"], wr, cr, page, land,
                  p["top"], p["bottom"], p["left"], p["right"], header_h)
    cell_w, code_h, write_h = m["cell_w"], m["code_h"], m["write_h"]

    # where the painter's (0, 0) is relative to the paper's corner (non-zero on some real printers)
    paper = printer.paperRect(QPrinter.Millimeter)
    page_rect = printer.pageRect(QPrinter.Millimeter)
    off_x, off_y = page_rect.left() - paper.left(), page_rect.top() - paper.top()

    painter = QPainter(printer)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    dpi = printer.resolution()
    s = dpi / 25.4 / U
    painter.scale(s, s)
    painter.translate(-off_x * U, -off_y * U)

    code_font = QFont(family)
    code_font.setPixelSize(max(4, int(round(em * U))))
    bold_font = QFont(code_font)
    bold_font.setBold(True)
    mark_font = QFont(code_font)
    mark_font.setPixelSize(max(4, int(round(em * 0.8 * U))))
    line_w = max(0.2, 0.3 * p["scale"] / 100.0)         # mm
    tick = min(write_h * 0.35, 1.6)                      # little end ticks so neighbouring cells stay separate

    n_pages = len(lay["pages"])
    drawn = []
    for pi, rows_on_page in enumerate(lay["pages"]):
        if pi:
            printer.newPage()
        if preview_bg is not None and not preview_bg.isNull():       # preview only: never part of a print or PDF
            painter.save()
            painter.setOpacity(0.55)
            painter.drawImage(QRectF(0, 0, _mm(paper_w), _mm(paper_h)), preview_bg)
            painter.restore()
        x0, y = p["left"], p["top"]
        if pi == 0:
            painter.setPen(TEXT_PEN)
            painter.setFont(title_font)
            painter.drawText(QRectF(_mm(x0), _mm(y), _mm(pw), title_h), wrap, TITLE)
            painter.setFont(key_font)
            painter.drawText(QRectF(_mm(x0), _mm(y) + title_h, _mm(pw), key_h), wrap, key_line)
            y += header_h + code_h * 0.5
        for ri in rows_on_page:
            row = lay["rows"][ri]
            h = lay["heights"][ri]
            painter.setPen(TEXT_PEN)
            painter.setFont(bold_font if row["kind"] == "label" else code_font)
            if row["cont"]:
                painter.save()
                painter.setFont(mark_font)
                painter.setPen(QColor("#666666"))
                painter.drawText(QRectF(_mm(x0 - cell_w * 1.6), _mm(y), _mm(cell_w * 1.5), _mm(code_h)),
                                 int(Qt.AlignRight | Qt.AlignVCenter), "↪")
                painter.restore()
                painter.setFont(code_font)
            for ci, (ch, has_line) in enumerate(L.cells(row["text"], bool(p["add_lines"]) and row["kind"] == "code")):
                cx = x0 + ci * cell_w
                if ch != " ":
                    painter.drawText(QRectF(_mm(cx), _mm(y), _mm(cell_w), _mm(code_h)), int(Qt.AlignCenter), ch)
                if has_line:
                    ly = y + code_h + write_h
                    painter.save()
                    pen = QPen(QColor("#000000"), _mm(line_w))
                    pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(pen)
                    painter.drawLine(int(_mm(cx)), int(_mm(ly)), int(_mm(cx + cell_w)), int(_mm(ly)))
                    drawn.append((pi, round(cx, 4), round(cx + cell_w, 4), round(ly, 4)))
                    thin = QPen(QColor("#000000"), _mm(line_w * 0.7))
                    thin.setCapStyle(Qt.FlatCap)
                    painter.setPen(thin)
                    for tx in (cx, cx + cell_w):
                        painter.drawLine(int(_mm(tx)), int(_mm(ly)), int(_mm(tx)), int(_mm(ly - tick)))
                    painter.restore()
            y += h
    painter.end()
    return {"pages": n_pages, "lines": drawn}


def configure_printer(printer: QPrinter, page: str, landscape: bool):
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4 if page == "a4" else QPageSize.PageSizeId.Letter))
    printer.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
    printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
    printer.setFullPage(True)


class WorksheetDialog(QDialog):
    def __init__(self, parent, code: str, plain: str, key_line: str, settings: dict):
        super().__init__(parent)
        self.setWindowTitle("Print Worksheet")
        self.resize(1180, 820)
        self.setStyleSheet(theme.style(DIALOG_STYLE) + theme.style("""
            QLabel { font-size: 11pt; }
            QSlider::groove:horizontal { height: 6px; background: #3a2060; border-radius: 3px; }
            QSlider::handle:horizontal { background: #b44cff; width: 18px; margin: -6px 0; border-radius: 9px; }
            QDoubleSpinBox, QSpinBox, QComboBox { background: #0b0910; color: #e9d8ff; border: 2px solid #8a3fc4;
                border-radius: 8px; padding: 0 6px; font-size: 11pt; }
            QCheckBox { font-size: 11pt; }"""))
        self.code, self.plain, self.key_line = code, plain, key_line
        ws = settings.get("worksheet", {})
        self.presets = dict(ws.get("presets", {}))
        self.last_preset = ws.get("last_preset", "")
        self.bg_image = QImage()
        self._landscape = bool(ws.get("landscape", DEFAULTS["landscape"]))

        # --- controls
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
            sp.setValue(float(ws.get(key, DEFAULTS[key])))
            sp.setFixedHeight(CONTROL_H)
            sp.setToolTip(f"{label} margin: how far the worksheet starts from the paper edge")
            self.margins[key] = sp
            grid.addWidget(QLabel(label), i, 0)
            grid.addWidget(sp, i, 1)

        self.lines_chk = QCheckBox("Add answer lines")
        self.lines_chk.setChecked(bool(ws.get("add_lines", DEFAULTS["add_lines"])))
        self.lines_chk.setToolTip("Draw a line under every letter so you can write the answer")
        self.plain_chk = QCheckBox("Include my Secret Code?")
        self.plain_chk.setChecked(bool(ws.get("include_plain", DEFAULTS["include_plain"])))
        self.plain_chk.setToolTip("Also print the readable message under the code (no answer lines)")

        self.preset_box = QComboBox()
        self.preset_box.setToolTip("Saved scale and margins, for example one for each pre-printed paper")
        save_btn, del_btn = QPushButton("Save as…"), QPushButton("Delete")
        for b in (save_btn, del_btn):
            b.setObjectName("pv")
        save_btn.setToolTip("Remember the current scale and margins under a name")
        del_btn.setToolTip("Forget the chosen preset")
        bg_btn, bg_clear = QPushButton("Load picture (preview only)…"), QPushButton("Remove")
        for b in (bg_btn, bg_clear):
            b.setObjectName("pv")
        bg_btn.setToolTip("Show a scan of your pre-printed paper under the preview to line things up. It is never printed.")
        print_btn, pdf_btn, close_btn = QPushButton("Print"), QPushButton("Save as PDF"), QPushButton("Close")
        for b in (print_btn, pdf_btn, close_btn):
            b.setObjectName("pv")
        print_btn.setProperty("primary", True)
        for w in (self.page_box, self.scale_spin, self.preset_box):
            w.setFixedHeight(CONTROL_H)

        # --- layout
        side = QVBoxLayout()
        side.setSpacing(8)

        def heading(text):
            lab = QLabel(text)
            lab.setStyleSheet("font-weight: 700; color: #c98bff;")
            return lab

        row = QHBoxLayout()
        row.addWidget(self.page_box, 1)
        row.addWidget(self.portrait_btn)
        row.addWidget(self.landscape_btn)
        side.addWidget(heading("Page"))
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
        side.addWidget(heading("Saved settings"))
        side.addWidget(self.preset_box)
        row = QHBoxLayout()
        row.addWidget(save_btn)
        row.addWidget(del_btn)
        side.addLayout(row)
        side.addWidget(heading("Paper picture"))
        side.addWidget(bg_btn)
        side.addWidget(bg_clear)
        side.addStretch()
        side.addWidget(print_btn)
        side.addWidget(pdf_btn)
        side.addWidget(close_btn)
        side_w = QWidget()
        side_w.setLayout(side)
        side_w.setFixedWidth(300)

        self.printer = QPrinter(QPrinter.ScreenResolution)
        self._apply_page(self.printer)
        self.preview = QPrintPreviewWidget(self.printer)
        self.preview.paintRequested.connect(lambda pr: self._paint(pr, preview=True))
        lay = QHBoxLayout(self)
        lay.addWidget(side_w)
        lay.addWidget(self.preview, 1)

        # --- starting values and wiring
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(90)
        self.timer.timeout.connect(self._update_preview)
        self._set_scale(int(ws.get("scale", DEFAULTS["scale"])))
        self._refresh_presets(self.last_preset)
        self.scale_slider.valueChanged.connect(self._scale_from_slider)
        self.scale_spin.valueChanged.connect(self._scale_from_spin)
        for sp in self.margins.values():
            sp.valueChanged.connect(self._changed)
        self.page_box.currentIndexChanged.connect(self._page_changed)
        self.landscape_btn.toggled.connect(self._page_changed)
        self.lines_chk.toggled.connect(self._changed)
        self.plain_chk.toggled.connect(self._changed)
        self.fit_btn.clicked.connect(self.fit_to_width)
        self.preset_box.activated.connect(self._preset_chosen)
        save_btn.clicked.connect(self._save_preset)
        del_btn.clicked.connect(self._delete_preset)
        bg_btn.clicked.connect(self._load_bg)
        bg_clear.clicked.connect(self._clear_bg)
        print_btn.clicked.connect(self.print_now)
        pdf_btn.clicked.connect(self.save_pdf)
        close_btn.clicked.connect(self.accept)
        QTimer.singleShot(0, self._first_show)

    # ---- state
    def params(self) -> dict:
        return {"add_lines": self.lines_chk.isChecked(), "include_plain": self.plain_chk.isChecked(),
                "scale": self.scale_spin.value(), "top": self.margins["top"].value(), "bottom": self.margins["bottom"].value(),
                "left": self.margins["left"].value(), "right": self.margins["right"].value(),
                "page": self.page_box.currentData(), "landscape": self.landscape_btn.isChecked()}

    def choices(self) -> dict:
        return {"worksheet": {**self.params(), "presets": self.presets, "last_preset": self.last_preset}}

    # ---- painting (one path for preview, print and PDF)
    def _paint(self, printer: QPrinter, preview: bool = False):
        paint_worksheet(printer, self.code, self.plain, self.key_line, self.params(),
                        self.bg_image if preview else None)

    def _apply_page(self, printer: QPrinter):
        configure_printer(printer, self.page_box.currentData() if hasattr(self, "page_box") else "letter",
                          self.landscape_btn.isChecked() if hasattr(self, "landscape_btn") else False)

    def _first_show(self):
        self.preview.fitToWidth()
        self.preview.updatePreview()

    def _update_preview(self):
        self._apply_page(self.printer)
        self.preview.updatePreview()

    def _changed(self, *_):
        self.timer.start()

    def _page_changed(self, *_):
        self._changed()

    # ---- scale
    def _set_scale(self, v: int):
        v = max(L.MIN_SCALE, min(L.MAX_SCALE, int(v)))
        for w in (self.scale_slider, self.scale_spin):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._changed()

    def _scale_from_slider(self, v):
        self._set_scale(v)

    def _scale_from_spin(self, v):
        self._set_scale(v)

    def fit_to_width(self):
        wr, cr = font_ratios(mono_family())
        p = self.params()
        pw, _ = L.printable(p["page"], p["landscape"], p["top"], p["bottom"], p["left"], p["right"])
        self._set_scale(L.fit_scale(L.longest_line(self.code), pw, L.metrics(100, wr, cr)["cell_w"]))

    # ---- presets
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
            self.margins[key].setValue(float(pr.get(key, DEFAULTS[key])))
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
    def _load_bg(self):
        path, _ = QFileDialog.getOpenFileName(self, "Paper picture", "", "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.bg_image = QImage(path)
            self._changed()

    def _clear_bg(self):
        self.bg_image = QImage()
        self._changed()

    # ---- output
    def _job_printer(self, fmt=QPrinter.HighResolution) -> QPrinter:
        pr = QPrinter(fmt)
        self._apply_page(pr)
        return pr

    def print_now(self):
        pr = self._job_printer()
        if QPrintDialog(pr, self).exec() != QPrintDialog.Accepted:
            return
        # the user may have picked another paper size or orientation in the dialog: follow it
        size = pr.pageLayout().pageSize().id()
        idx = self.page_box.findData("a4" if size == QPageSize.PageSizeId.A4 else "letter")
        self.page_box.setCurrentIndex(idx)
        (self.landscape_btn if pr.pageLayout().orientation() == QPageLayout.Landscape else self.portrait_btn).setChecked(True)
        pr.setFullPage(True)
        pr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
        self._paint(pr)

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save as PDF", "TAG Cypher worksheet.pdf", "PDF (*.pdf)")
        if not path:
            return
        pr = self._job_printer(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(path)
        self._paint(pr)
        QMessageBox.information(self, "Saved", f"Saved your worksheet:\n{path}")
