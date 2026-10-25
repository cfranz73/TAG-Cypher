"""Pure layout maths for the answer-line worksheet (no Qt, no GUI).

Mirrored line for line by website/print_layout.js; tests/vectors.json holds the cases both must agree on.
All lengths are millimetres.
"""
import math

TAB_WIDTH = 4                       # a tab is always expanded to exactly this many spaces
PAGES = {"letter": (215.9, 279.4), "a4": (210.0, 297.0)}   # portrait width, height
MIN_SCALE, MAX_SCALE = 50, 200      # percent
BASE_PT = 16.0                      # code font size at 100 %
PT_MM = 0.352778                    # one point in mm
CODE_ROW_EM = 1.25                  # height of the code row, in em
WRITE_ROW_CAP = 1.6                 # height of the handwriting row, in capital heights (must be >= 1.3)
CELL_PAD = 1.15                     # a cell is a little wider than the letter, so letters and answer lines have room
ROW_GAP_EM = 0.3                    # breathing space under the answer line, so it clearly belongs to the row above
EPS = 1e-9


def r4(x: float) -> float:
    """Round to 4 decimals so Python and JavaScript print identical numbers."""
    return round(x + 0.0, 4)


def normalize(text: str) -> str:
    """\\r\\n and \\r become \\n; every tab becomes exactly TAB_WIDTH spaces."""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " " * TAB_WIDTH)


def is_letter(ch: str) -> bool:
    """Only A-Z / a-z get an answer line (the ring has no digits)."""
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z")


def split_rows(text: str, cols: int, kind: str = "code"):
    """One row per typed line; a line longer than `cols` is cut at a character boundary into continuation rows.

    A blank line is a row with empty text. Spaces are kept exactly. Returns [{line, cont, text, kind}].
    """
    cols = max(1, int(cols))
    rows = []
    for li, line in enumerate(normalize(text).split("\n")):
        chars = list(line)
        if not chars:
            rows.append({"line": li, "cont": False, "text": "", "kind": kind})
            continue
        for k in range(0, len(chars), cols):
            rows.append({"line": li, "cont": k > 0, "text": "".join(chars[k:k + cols]), "kind": kind})
    return rows


def cells(row_text: str, add_lines: bool = True):
    """[(character, has_answer_line)] for one row. Spaces, digits, punctuation never get a line."""
    return [(ch, bool(add_lines) and is_letter(ch)) for ch in row_text]


def longest_line(text: str) -> int:
    """Characters in the longest typed line (after tab expansion)."""
    return max((len(list(line)) for line in normalize(text).split("\n")), default=0)


def metrics(scale: float, width_ratio: float, cap_ratio: float, base_pt: float = BASE_PT):
    """Cell and row sizes for a scale (percent); width_ratio / cap_ratio are the font's advance and capital height per em."""
    em = base_pt * PT_MM * scale / 100.0
    cap = em * cap_ratio
    code_h = em * CODE_ROW_EM
    write_h = max(cap * WRITE_ROW_CAP, cap * 1.3)
    gap_h = em * ROW_GAP_EM
    return {"em": r4(em), "cell_w": r4(em * width_ratio * CELL_PAD), "cap_h": r4(cap), "code_h": r4(code_h),
            "write_h": r4(write_h), "gap_h": r4(gap_h), "pair_h": r4(code_h + write_h + gap_h)}


def page_size(page: str, landscape: bool):
    w, h = PAGES.get(page, PAGES["letter"])
    return (h, w) if landscape else (w, h)


def printable(page: str, landscape: bool, top: float, bottom: float, left: float, right: float):
    """(width, height) inside the margins, never below 10 mm."""
    w, h = page_size(page, landscape)
    return r4(max(10.0, w - left - right)), r4(max(10.0, h - top - bottom))


def cols_for(printable_w: float, cell_w: float) -> int:
    return max(1, int(math.floor(printable_w / cell_w + EPS)))


def fit_scale(max_chars: int, printable_w: float, cell_w_at_100: float) -> int:
    """Largest whole-percent scale (50..200) at which the longest line fits the printable width."""
    if max_chars <= 0 or cell_w_at_100 <= 0:
        return 100
    best = MIN_SCALE
    for s in range(MIN_SCALE, MAX_SCALE + 1):
        if max_chars * cell_w_at_100 * s / 100.0 <= printable_w + EPS:
            best = s
    return best


def paginate(heights, first_avail: float, avail: float):
    """Greedy pages of row indices. A row (a code row together with its answer row) is never split;
    a row taller than a whole page goes alone on its own page."""
    pages, cur, used, room = [], [], 0.0, first_avail
    for i, h in enumerate(heights):
        if cur and used + h > room + EPS:
            pages.append(cur)
            cur, used, room = [], 0.0, avail
        cur.append(i)
        used += h
    pages.append(cur)
    return pages


def build(code: str, plain: str, include_plain: bool, add_lines: bool, scale: float, width_ratio: float, cap_ratio: float,
          page: str, landscape: bool, top: float, bottom: float, left: float, right: float, header_h: float,
          footer_h: float = 0.0):
    """Everything the printer (or the on-page preview) needs: rows, their heights and the page breaks.

    footer_h > 0 reserves room for the personal note at the bottom of the LAST page; if the last page is too full for it,
    the note gets a page of its own (an empty list at the end of `pages`)."""
    m = metrics(scale, width_ratio, cap_ratio)
    pw, ph = printable(page, landscape, top, bottom, left, right)
    cols = cols_for(pw, m["cell_w"])
    rows = split_rows(code, cols, "code")
    if include_plain and plain.strip():
        rows.append({"line": -1, "cont": False, "text": "My message:", "kind": "label"})
        rows += split_rows(plain, cols, "plain")
    heights = [m["pair_h"] if (r["kind"] == "code" and add_lines) else m["code_h"] for r in rows]
    gap = m["code_h"] * 0.5
    pages = paginate(heights, max(0.0, ph - header_h - gap), ph)
    if footer_h > 0:
        used = sum(heights[i] for i in pages[-1]) + (header_h + gap if len(pages) == 1 else 0.0)
        if used + footer_h > ph + EPS:
            pages.append([])
    return {"metrics": m, "cols": cols, "printable_w": pw, "printable_h": ph, "rows": rows,
            "heights": [r4(h) for h in heights], "pages": pages}
