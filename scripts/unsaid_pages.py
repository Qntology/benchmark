#!/usr/bin/env python3
"""A plan of synthetic shop pages again, with pages whose boxes do not say what they are (no nav, footer or main, made-up class names).

    python scripts/unsaid_pages.py PLAN.jsonl OUT.jsonl --folder PAGES

The counting programs take the new plan as they took the old one; the truths come from the page it was drawn from.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import unsaid_pages  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--folder", type=Path, required=True)
    args = parser.parse_args()
    print(unsaid_pages.write(args.plan, args.out, args.folder), "pages")
