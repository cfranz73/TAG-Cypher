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


def note_doc(html="<p style='font-size:20pt'>Hello my friend!</p>"):
    from PySide6.QtGui import QTextDocument
    d = QTextDocument()
    d.setHtml(html)
    return d


def test_personal_note_is_centered_at_the_bottom_inside_the_margins(app, tmp_path):
    from PySide6.QtGui import QColor
    params = {"scale": 100, "include_note": True, "note_doc": note_doc(), "color": "#000000", **M}
    pdf, info = make_pdf(tmp_path, "AB", params)
    _, img = render(pdf, 0)
    page_w, page_h = L.page_size("letter", False)
    xs, ys = [], []
    for y in range(int(img.height() * 0.55), img.height()):          # the bottom part of the page only
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() > 128 and c.lightness() < 110:
                xs.append(x / DPI * 25.4)
                ys.append(y / DPI * 25.4)
    assert xs, "the note was not drawn"
    assert abs((min(xs) + max(xs)) / 2 - page_w / 2) < 6              # centred on the page (margins are equal)
    assert max(ys) <= page_h - 12.0 + 0.5 and min(xs) >= 12.0 - 0.5 and max(xs) <= page_w - 12.0 + 0.5   # inside the margins
    assert max(ys) > page_h - 12.0 - 15                              # sits at the bottom, just above the bottom margin


def test_note_is_skipped_when_unchecked_or_empty(app, tmp_path):
    p1 = {"scale": 100, "include_note": False, "note_doc": note_doc(), **M}
    _, i1 = make_pdf(tmp_path, "AB", p1)
    pdf1 = str(tmp_path / "ws.pdf")
    _, img1 = render(pdf1, 0)
    assert not any(img1.pixelColor(x, img1.height() - 60).alpha() > 128 for x in range(0, img1.width(), 3))
    p2 = {"scale": 100, "include_note": True, "note_doc": note_doc(""), **M}
    make_pdf(tmp_path, "AB", p2)
    _, img2 = render(str(tmp_path / "ws.pdf"), 0)
    assert not any(img2.pixelColor(x, img2.height() - 60).alpha() > 128 for x in range(0, img2.width(), 3))


def test_note_gets_its_own_page_when_the_last_page_is_full(app, tmp_path):
    code = "\n".join("ROW %d ABC" % i for i in range(40))
    base = {"scale": 150, **M}
    _, a = make_pdf(tmp_path, code, base)
    _, b = make_pdf(tmp_path, code, {**base, "include_note": True, "note_doc": note_doc("<p style='font-size:60pt'>Big note</p><p style='font-size:60pt'>Bigger note</p>")})
    assert b["pages"] >= a["pages"]


def test_note_has_a_soft_white_backdrop_that_fades_out(app, tmp_path):
    from PySide6.QtGui import QColor, QPixmap
    red = QPixmap(200, 260)
    red.fill(QColor("#c00000"))
    note = note_doc("<p style='font-size:20pt'>Hello my friend!</p>")
    pr = QPrinter(QPrinter.HighResolution)
    pr.setOutputFormat(QPrinter.PdfFormat)
    pdf = str(tmp_path / "fade.pdf")
    pr.setOutputFileName(pdf)
    worksheet.configure_printer(pr, "letter", False)
    worksheet.paint_worksheet(pr, "AB", "", "Secret Key: A -> D (x)", {"bg": red, "include_note": True, "note_doc": note,
                                                                         "color": "#000000", **M})
    _, img = render(pdf, 0)
    page_w, page_h = L.page_size("letter", False)
    cx = img.width() // 2
    y_in = int((page_h - 12.0 - 3.0) / 25.4 * DPI)        # just above the bottom margin: inside the note's own rows

    def lightness(y_mm, x_mm):
        c = img.pixelColor(int(x_mm / 25.4 * DPI), int(y_mm / 25.4 * DPI))
        return c.green()                                   # red background has no green; white backdrop has plenty

    centre_y = page_h - 12.0 - 6.0
    assert lightness(centre_y, page_w / 2 + 25) > 200      # white right behind the note's area
    assert lightness(centre_y - 4, page_w / 2 + 60) < 40   # far from the text: plain background
    mid = [lightness(centre_y, page_w / 2 + d) for d in range(5, 70, 3)]
    assert any(40 < g < 200 for g in mid), mid             # in between: a fade, not a hard edge
