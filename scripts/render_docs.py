#!/usr/bin/env python3
"""Regenerate docs/generated/*.md from ledgers and contracts."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.render_docs import render_all  # noqa: E402


if __name__ == "__main__":
    for output in render_all():
        print(output)
    raise SystemExit(0)