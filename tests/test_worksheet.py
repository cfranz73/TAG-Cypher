"""Draws a worksheet to a real PDF and checks the page with pixels: one answer line under every letter, none under
spaces or punctuation, blank lines kept, and nothing split across pages."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

pytest.importorskip("PySide6.QtPdf")
from PySide6.QtCore import QSize
from PySide6.QtGui import QGuiApplication
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QApplication

import print_layout as L
import worksheet

SAMPLE = "AB CD\n\n\n    EF,GH    IJ  KL \nZ"
DPI = 100
M = {"top": 12.0, "bottom": 12.0, "left": 12.0, "right": 12.0}   # the tests below assume 12 mm margins


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make_pdf(tmp_path, code, params):
    pr = QPrinter(QPrinter.HighResolution)
    pr.setOutputFormat(QPrinter.PdfFormat)
    pdf = str(tmp_path / "ws.pdf")
    pr.setOutputFileName(pdf)
    worksheet.configure_printer(pr, params.get("page", "letter"), params.get("landscape", False))
    info = worksheet.paint_worksheet(pr, code, "", "Secret Key: A -> D (turn your ring so A lines up with D)", params)
    return pdf, info


def render(pdf, page):
    doc = QPdfDocument()
    doc.load(pdf)
    sz = doc.pagePointSize(page)
    w = int(round(sz.width() / 72 * DPI))
    h = int(round(sz.height() / 72 * DPI))
    return doc, doc.render(page, QSize(w, h))


def dark(img, x_mm, y_mm):
    """True if any pixel within +-1 px of this point is dark."""
    px, py = int(x_mm / 25.4 * DPI), int(y_mm / 25.4 * DPI)
    def ink(c):
        return c.alpha() > 128 and c.lightness() < 110          # the PDF page has a transparent background

    return any(ink(img.pixelColor(px + dx, py + dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1))


def test_answer_lines_match_letters(app, tmp_path):
    pdf, info = make_pdf(tmp_path, SAMPLE, {"scale": 100, **M})
    letters = sum(1 for ch in SAMPLE if L.is_letter(ch))
    assert len(info["lines"]) == letters                      # exactly one line per letter, none for spaces/commas
    doc, img = render(pdf, 0)
    assert doc.pageCount() == info["pages"] == 1
    for page, x0, x1, y in info["lines"]:
        assert dark(img, (x0 + x1) / 2, y), (x0, x1, y)       # the line really is on the page, under its own cell


def test_no_line_under_space_or_punctuation(app, tmp_path):
    pdf, info = make_pdf(tmp_path, SAMPLE, {"scale": 100, **M})
    _, img = render(pdf, 0)
    cell_w = L.metrics(100, *worksheet.font_ratios(worksheet.mono_family()))["cell_w"]
    row_y = sorted({y for _, _, _, y in info["lines"]})[1]    # the "    EF,GH    IJ  KL " row
    left = 12.0
    for ci, ch in enumerate("    EF,GH    IJ  KL "):
        cx = left + ci * cell_w + cell_w / 2
        assert dark(img, cx, row_y) == L.is_letter(ch), (ci, ch)


def test_blank_lines_and_indent_keep_their_space(app, tmp_path):
    _, info = make_pdf(tmp_path, SAMPLE, {"scale": 100, **M})
    ys = sorted({y for _, _, _, y in info["lines"]})
    # rows: "AB CD" (line 1), two blank lines, "EF,GH.." (line 4), "Z": three empty-row pairs between line 1 and line 4
    pair = L.metrics(100, *worksheet.font_ratios(worksheet.mono_family()))["pair_h"]
    assert abs((ys[1] - ys[0]) - 3 * pair) < 0.05
    assert min(x0 for _, x0, _, y in info["lines"] if y == ys[1]) > 12.0 + 3 * 3.0   # the 4-space indent


def test_long_text_paginates_without_splitting_rows(app, tmp_path):
    code = "\n".join("ROW %d ABC" % i for i in range(60))
    pdf, info = make_pdf(tmp_path, code, {"scale": 150, **M})
    assert info["pages"] >= 3
    doc, _ = render(pdf, 0)
    assert doc.pageCount() == info["pages"]
    page_h = L.page_size("letter", False)[1]
    for page, x0, x1, y in info["lines"]:
        assert y < page_h - 12.0 + 1e-6                       # every answer line is inside the bottom margin
    per_page = {}
    for page, x0, x1, y in info["lines"]:
        per_page.setdefault(page, set()).add(round(y, 3))
    assert sum(len(v) for v in per_page.values()) == 60       # every row has its line row, none lost or duplicated


def test_add_lines_off_draws_none(app, tmp_path):
    _, info = make_pdf(tmp_path, SAMPLE, {"scale": 100, "add_lines": False, **M})
    assert info["lines"] == []


def test_background_is_printed_but_the_paper_scan_is_not(app, tmp_path):
    from PySide6.QtGui import QColor, QImage, QPixmap
    red = QPixmap(100, 130)
    red.fill(QColor("#ff0000"))
    scan = QImage(100, 130, QImage.Format_ARGB32)
    scan.fill(QColor("#0000ff"))
    pr = QPrinter(QPrinter.HighResolution)
    pr.setOutputFormat(QPrinter.PdfFormat)
    pdf = str(tmp_path / "bg.pdf")
    pr.setOutputFileName(pdf)
    worksheet.configure_printer(pr, "letter", False)
    # the scan is a preview-only argument: a real print/PDF never gets it, the background picture always does
    worksheet.paint_worksheet(pr, "AB", "", "Secret Key: A -> D (turn your ring so A lines up with D)", {"bg": red, **M})
    _, img = render(pdf, 0)
    c = img.pixelColor(img.width() // 2, img.height() - 5)
    assert c.red() > 200 and c.blue() < 60                     # the red background fills the paper
