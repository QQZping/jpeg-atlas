#!/usr/bin/env python3
"""Bump the package version in pyproject.toml and jpeg_atlas/__init__.py.

Usage: python scripts/bump_version.py 0.2.0
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", argv[1]):
        print("usage: bump_version.py X.Y.Z", file=sys.stderr)
        return 2
    version = argv[1]

    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    new_text, n = re.subn(r'(?m)^version = "[^"]+"', f'version = "{version}"', text, count=1)
    if n != 1:
        raise SystemExit("could not find version in pyproject.toml")
    pyproject.write_text(new_text, encoding="utf-8")

    init = ROOT / "jpeg_atlas" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    new_text, n = re.subn(r'(?m)^__version__ = "[^"]+"', f'__version__ = "{version}"', text, count=1)
    if n != 1:
        raise SystemExit("could not find __version__ in jpeg_atlas/__init__.py")
    init.write_text(new_text, encoding="utf-8")

    citation = ROOT / "CITATION.cff"
    if citation.exists():
        text = citation.read_text(encoding="utf-8")
        new_text, n = re.subn(r'(?m)^version: "[^"]+"', f'version: "{version}"', text, count=1)
        if n == 1:
            citation.write_text(new_text, encoding="utf-8")

    print(f"bumped to {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
