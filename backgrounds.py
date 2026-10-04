"""Finds the Preview background images: art/output_###.png (### = the image number)."""
import os
import re
import sys

PATTERN = re.compile(r"^output_(\d+)\.png$", re.IGNORECASE)


def art_dir() -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "art")


def list_backgrounds(folder: str = None):
    """[(number, filename, full path)] for every art/output_###.png, sorted by number."""
    folder = folder or art_dir()
    found = []
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    for name in names:
        m = PATTERN.match(name)
        if m:
            found.append((int(m.group(1)), name, os.path.join(folder, name)))
    return sorted(found)
