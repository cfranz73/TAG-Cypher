"""The page engine behind the Preview: the Secret Code on a background picture, an answer line under every letter.

ONE paint function (paint_worksheet) draws the preview, the real print and the PDF, so the preview cannot drift.
Layout maths lives in print_layout.py (pure, mirrored by website/print_layout.js). The window is in preview.py.
"""
from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import (
    QAbstractTextDocumentLayout, QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter,
    QLinearGradient, QPainterPath, QPalette, QPen, QTextCursor, QTextDocument, QTextOption,
)
from PySide6.QtPrintSupport import QPrinter

import print_layout as L

U = 100.0   # painter units per millimetre (0.01 mm): whole-number pixel sizes stay precise
DEFAULTS = {"add_lines": True, "include_plain": False, "include_note": False, "scale": 100, "top": 25.0, "bottom": 25.0, "left": 25.0,
            "right": 25.0, "page": "letter", "landscape": False}
KEY_FONT = "Comic Sans MS"   # the Secret Key line is always Comic Sans
# A pen that differs from a fresh painter's default (black, width 1): the preview records only pen CHANGES and replays them
# with the widget's own default text colour, which is light on our dark theme. Width 2 forces the colour to be recorded.
TEXT_WIDTH = 2
PX_MM = 25.4 / 96.0          # one pixel of a QTextDocument, in millimetres (at 100 %)
NOTE_PAD_MM = 3.0            # solid white this far around the note's text (at 100 %) ...
NOTE_FADE_MM = 6.0           # ... then it fades out over this much more, so the note is easy to read on any background
NOTE_BACKDROP_ALPHA = 0.9


def backdrop_image(w_mm: float, h_mm: float, fade_mm: float, ppm: float = 10.0) -> QImage:
    """A white rectangle whose edges fade out smoothly to nothing (w_mm x h_mm is the whole picture, fade included)."""
    iw, ih = max(2, int(w_mm * ppm)), max(2, int(h_mm * ppm))
    img = QImage(iw, ih, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(255, 255, 255))
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    for horizontal in (True, False):
        size = iw if horizontal else ih
        f = min(0.5, fade_mm * ppm / size)
        g = QLinearGradient(0, 0, size if horizontal else 0, 0 if horizontal else size)
        for t, a in ((0.0, 0), (0.25, 0.16), (0.5, 0.5), (0.75, 0.84), (1.0, 1.0)):   # a smooth (smoothstep) ramp
            g.setColorAt(f * t, QColor(0, 0, 0, int(255 * a)))
            g.setColorAt(1 - f * t, QColor(0, 0, 0, int(255 * a)))
        p.fillRect(img.rect(), g)
    p.end()
    return img


def note_document(source: QTextDocument, text_width_px: float) -> QTextDocument:
    """A copy of the Personal Note, laid out centred at the given width (the user's own fonts, colours and pictures are kept)."""
    doc = source.clone()
    doc.setDocumentMargin(0)
    opt = QTextOption(doc.defaultTextOption())
    opt.setAlignment(Qt.AlignHCenter)
    doc.setDefaultTextOption(opt)
    cur = QTextCursor(doc)
    cur.select(QTextCursor.Document)
    fmt = cur.blockFormat()
    fmt.setAlignment(Qt.AlignHCenter)
    cur.mergeBlockFormat(fmt)
    doc.setTextWidth(text_width_px)
    return doc


def mono_family() -> str:
    """Consolas, then Courier New, then whatever monospace the system has."""
    fams = set(QFontDatabase.families())
    for name in ("Consolas", "Courier New"):
        if name in fams:
            return name
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()


def font_ratios(family: str):
    """(advance of one character, capital height), both per em, measured from the real font ("M" is the widest letter)."""
    f = QFont(family)
    f.setPixelSize(1000)
    fm = QFontMetricsF(f)
    cap = fm.capHeight() / 1000.0
    return fm.horizontalAdvance("M") / 1000.0, (cap if cap > 0.2 else 0.7)


def _mm(v: float) -> float:
    return v * U


def paint_worksheet(printer: QPrinter, code: str, plain: str, key_line: str, params: dict, preview_bg: QImage = None) -> dict:
    """Draw every page onto `printer` (a preview, a real printer or a PDF).

    params: the keys of DEFAULTS plus "font" (family), "color" (#rrggbb) and "bg" (a QPixmap, already turned for landscape;
    it IS printed). `preview_bg` is a scan of pre-printed paper that is drawn for the preview only.
    Returns {"pages": n, "lines": [(page, x0_mm, x1_mm, y_mm)]}: every answer line that was drawn (used by the tests).
    """
    p = {**DEFAULTS, **params}
    family = p.get("font") or mono_family()
    ink = QColor(p.get("color") or "#000000")
    text_pen = QPen(ink, TEXT_WIDTH)
    bg = p.get("bg")
    wr, cr = font_ratios(family)
    page, land = p["page"], bool(p["landscape"])
    paper_w, paper_h = L.page_size(page, land)
    m = L.metrics(p["scale"], wr, cr)
    pw, ph = L.printable(page, land, p["top"], p["bottom"], p["left"], p["right"])

    # the header is the Secret Key line (two lines: the key, then the explanation); measured with the real font so
    # pagination knows how much room page 1 has
    em = m["em"]
    key_text = key_line.replace(" (", "\n(")
    key_font = QFont(KEY_FONT)
    key_font.setPixelSize(max(4, int(round(em * 0.85 * U))))
    wrap = int(Qt.AlignLeft | Qt.TextWordWrap)
    key_h = QFontMetricsF(key_font).boundingRect(QRectF(0, 0, pw * U, 1e7), wrap, key_text).height()
    header_h = key_h / U + em * 0.3

    # the Personal Note (optional): centred at the bottom of the last page, inside the margins
    note_src = p.get("note_doc")
    note, note_h, footer_h = None, 0.0, 0.0
    if p.get("include_note") and note_src is not None and not note_src.isEmpty():
        k = PX_MM * p["scale"] / 100.0                       # millimetres per document pixel
        note = note_document(note_src, pw / k)
        note_h = note.size().height() * k
        footer_h = note_h + em * 0.5

    lay = L.build(code, plain, bool(p["include_plain"]), bool(p["add_lines"]), p["scale"], wr, cr, page, land,
                  p["top"], p["bottom"], p["left"], p["right"], header_h, footer_h)
    cell_w, code_h, write_h = m["cell_w"], m["code_h"], m["write_h"]

    # where the painter's (0, 0) is relative to the paper's corner (non-zero on some real printers)
    paper = printer.paperRect(QPrinter.Millimeter)
    page_rect = printer.pageRect(QPrinter.Millimeter)
    off_x, off_y = page_rect.left() - paper.left(), page_rect.top() - paper.top()

    painter = QPainter(printer)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.setRenderHint(QPainter.TextAntialiasing)
    s = printer.resolution() / 25.4 / U
    painter.scale(s, s)
    painter.translate(-off_x * U, -off_y * U)

    code_font = QFont(family)
    code_font.setPixelSize(max(4, int(round(em * U))))
    bold_font = QFont(code_font)
    bold_font.setBold(True)
    code_fm, bold_fm = QFontMetricsF(code_font), QFontMetricsF(bold_font)
    mark_font = QFont(code_font)
    mark_font.setPixelSize(max(4, int(round(em * 0.8 * U))))
    line_w = max(0.2, 0.3 * p["scale"] / 100.0)         # mm
    tick = min(write_h * 0.35, 1.6)                      # little end ticks so neighbouring cells stay separate

    n_pages = len(lay["pages"])
    drawn = []
    for pi, rows_on_page in enumerate(lay["pages"]):
        if pi:
            printer.newPage()
        if bg is not None and not bg.isNull():            # the background picture: fills the paper (cropped, never stretched)
            tw, th = _mm(paper_w), _mm(paper_h)
            k = max(tw / bg.width(), th / bg.height())
            sw, sh = tw / k, th / k
            painter.drawPixmap(QRectF(0, 0, tw, th), bg, QRectF((bg.width() - sw) / 2, (bg.height() - sh) / 2, sw, sh))
        if preview_bg is not None and not preview_bg.isNull():       # preview only: never part of a print or PDF
            painter.save()
            painter.setOpacity(0.55)
            painter.drawImage(QRectF(0, 0, _mm(paper_w), _mm(paper_h)), preview_bg)
            painter.restore()
        x0, y = p["left"], p["top"]
        if pi == 0:
            painter.setPen(text_pen)
            painter.setFont(key_font)
            painter.drawText(QRectF(_mm(x0), _mm(y), _mm(pw), key_h), wrap, key_text)
            y += header_h + code_h * 0.5
        for ri in rows_on_page:
            row = lay["rows"][ri]
            h = lay["heights"][ri]
            painter.setPen(text_pen)
            painter.setFont(bold_font if row["kind"] == "label" else code_font)
            if row["cont"]:
                painter.save()
                painter.setFont(mark_font)
                painter.drawText(QRectF(_mm(x0 - cell_w * 1.6), _mm(y), _mm(cell_w * 1.5), _mm(code_h)),
                                 int(Qt.AlignRight | Qt.AlignVCenter), "↪")
                painter.restore()
                painter.setFont(code_font)
            for ci, (ch, has_line) in enumerate(L.cells(row["text"], bool(p["add_lines"]) and row["kind"] == "code")):
                cx = x0 + ci * cell_w
                if ch != " ":
                    # the letter is drawn as an exact outline, centred on its cell by the font's own advance, so every
                    # letter has the same pitch at any resolution (no pixel rounding in the preview)
                    fm = bold_fm if row["kind"] == "label" else code_fm
                    path = QPainterPath()
                    path.addText(0, 0, bold_font if row["kind"] == "label" else code_font, ch)
                    gx = _mm(cx) + (_mm(cell_w) - fm.horizontalAdvance(ch)) / 2
                    gy = _mm(y) + (_mm(code_h) - fm.height()) / 2 + fm.ascent()
                    painter.fillPath(path.translated(gx, gy), ink)
                if has_line:
                    ly = y + code_h + write_h
                    painter.save()
                    pen = QPen(ink, _mm(line_w))
                    pen.setCapStyle(Qt.FlatCap)
                    painter.setPen(pen)
                    painter.drawLine(int(_mm(cx)), int(_mm(ly)), int(_mm(cx + cell_w)), int(_mm(ly)))
                    drawn.append((pi, round(cx, 4), round(cx + cell_w, 4), round(ly, 4)))
                    thin = QPen(ink, _mm(line_w * 0.7))
                    thin.setCapStyle(Qt.FlatCap)
                    painter.setPen(thin)
                    for tx in (cx, cx + cell_w):
                        painter.drawLine(int(_mm(tx)), int(_mm(ly)), int(_mm(tx)), int(_mm(ly - tick)))
                    painter.restore()
            y += h
        if note is not None and pi == n_pages - 1:       # bottom of the last page, centred, inside the margins
            z = p["scale"] / 100.0
            text_w = min(pw, note.idealWidth() * PX_MM * z)               # the widest line (the text is centred)
            pad, fade = NOTE_PAD_MM * z, NOTE_FADE_MM * z
            bw, bh = text_w + 2 * (pad + fade), note_h + 2 * (pad + fade)
            painter.save()                                                # soft white backdrop behind the note
            painter.setOpacity(NOTE_BACKDROP_ALPHA)
            painter.drawImage(QRectF(_mm(p["left"] + (pw - bw) / 2), _mm(paper_h - p["bottom"] - note_h - pad - fade),
                                     _mm(bw), _mm(bh)), backdrop_image(bw, bh, fade))
            painter.restore()
            painter.save()
            painter.translate(_mm(p["left"]), _mm(paper_h - p["bottom"] - note_h))
            s2 = _mm(PX_MM * p["scale"] / 100.0)
            painter.scale(s2, s2)
            ctx = QAbstractTextDocumentLayout.PaintContext()
            ctx.palette.setColor(QPalette.Text, ink)       # text without a colour of its own uses the letter colour
            note.documentLayout().draw(painter, ctx)
            painter.restore()
    painter.end()
    return {"pages": n_pages, "lines": drawn}


def configure_printer(printer: QPrinter, page: str, landscape: bool):
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4 if page == "a4" else QPageSize.PageSizeId.Letter))
    printer.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
    printer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
    printer.setFullPage(True)
