"""Runs the website's JavaScript (cipher.js, print_layout.js) inside Qt's JS engine against the SAME tests/vectors.json
that the Python tests use, so the app and the website are proven to agree without needing Node.js."""
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def test_website_js_matches_vectors():
    qml = pytest.importorskip("PySide6.QtQml")
    from PySide6.QtWidgets import QApplication   # the same kind of app object the other Qt tests use

    app = QApplication.instance() or QApplication([])
    engine = qml.QJSEngine()
    for path in (("website", "cipher.js"), ("website", "print_layout.js"), ("tests", "js", "vector_runner.js")):
        res = engine.evaluate(read(*path), os.path.join(*path))
        assert not res.isError(), f"{path}: {res.toString()}"
    engine.globalObject().setProperty("VECTORS_JSON", read("tests", "vectors.json"))
    res = engine.evaluate("JSON.stringify(runVectors(JSON.parse(VECTORS_JSON), TagCipher, TagLayout))")
    assert not res.isError(), res.toString()
    out = json.loads(res.toString())
    assert out["count"] > 50
    assert out["fails"] == [], "\n".join(out["fails"])
