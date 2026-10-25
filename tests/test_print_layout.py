import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

import print_layout as L
from cipher import decrypt, encrypt

with open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8") as f:
    V = json.load(f)


@pytest.mark.parametrize("c", V["cipher"])
def test_cipher_vectors(c):
    assert encrypt(c["text"], c["shift"]) == c["enc"]
    assert encrypt(decrypt(c["enc"], c["shift"]), c["shift"]) == c["enc"]


@pytest.mark.parametrize("c", V["normalize"])
def test_normalize(c):
    assert L.normalize(c["in"]) == c["out"]


@pytest.mark.parametrize("c", V["rows"])
def test_rows(c):
    assert [[r["line"], r["cont"], r["text"]] for r in L.split_rows(c["text"], c["cols"])] == c["rows"]


@pytest.mark.parametrize("c", V["cells"])
def test_cells(c):
    assert [[ch, line] for ch, line in L.cells(c["text"], c["add_lines"])] == c["cells"]


@pytest.mark.parametrize("c", V["longest"])
def test_longest(c):
    assert L.longest_line(c["text"]) == c["n"]


@pytest.mark.parametrize("c", V["fit"])
def test_fit(c):
    assert L.fit_scale(c["max_chars"], c["printable_w"], c["cell_w_100"]) == c["scale"]


@pytest.mark.parametrize("c", V["paginate"])
def test_paginate(c):
    assert L.paginate(c["heights"], c["first"], c["rest"]) == c["pages"]


@pytest.mark.parametrize("c", V["metrics"])
def test_metrics(c):
    assert L.metrics(c["scale"], c["width_ratio"], c["cap_ratio"]) == c["m"]


@pytest.mark.parametrize("c", V["printable"])
def test_printable(c):
    t, b, l, r = c["margins"]
    assert list(L.printable(c["page"], c["landscape"], t, b, l, r)) == [c["w"], c["h"]]


@pytest.mark.parametrize("c", V["build"], ids=lambda c: c["name"])
def test_build(c):
    out = L.build(**c["args"])
    assert out["cols"] == c["cols"]
    assert [[r["line"], r["cont"], r["text"], r["kind"]] for r in out["rows"]] == c["rows"]
    assert out["heights"] == c["heights"]
    assert out["pages"] == c["pages"]
    assert out["metrics"] == c["metrics"]


def test_acceptance_sample_is_preserved():
    """Two blank lines, a 4-space indent, a tab, double spaces and a trailing space all survive."""
    text = "AB\n\n\n    CD\tEF  GH \n"
    rows = L.split_rows(text, 80)
    assert [r["text"] for r in rows] == ["AB", "", "", "    CD    EF  GH ", ""]
    mask = [line for _, line in L.cells(rows[3]["text"])]
    assert mask == [False] * 4 + [True, True] + [False] * 4 + [True, True] + [False] * 2 + [True, True] + [False]


def test_no_lines_under_non_letters():
    assert all(not line for ch, line in L.cells(" ,.;:!?0123456789-", True))


def test_rows_never_split_across_pages():
    heights = [12.8355] * 37
    pages = L.paginate(heights, 200, 254)
    assert sorted(i for p in pages for i in p) == list(range(37))
    assert all(sum(heights[i] for i in p) <= 254 + 1e-6 for p in pages)


def test_write_row_is_at_least_1_3_times_cap_height():
    for sc in (50, 100, 200):
        m = L.metrics(sc, 0.55, 0.64)
        assert m["write_h"] >= 1.3 * m["cap_h"] - 1e-3
