#!/usr/bin/env python3
"""The world of pictures (louis-vision.encode): drawn paper, screens, tables, shapes and marks, by every setting an app opens the encoder with.

    python scripts/run_picture_world.py draw PICTURES
    python scripts/run_offline.py --repo LOUIS_VISION --log RUN.log -- picture_world.exe MODEL_DIR DENSE_HEAD PICTURES FOLDER whole pyramid packed
    python scripts/run_picture_world.py count PICTURES FOLDER [--settings whole pyramid packed]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import picture_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["draw", "count"])
    parser.add_argument("pictures", type=Path)
    parser.add_argument("place", type=Path, nargs="?")
    parser.add_argument("--settings", nargs="+", default=["whole", "pyramid", "packed"])
    args = parser.parse_args()
    if args.what == "draw":
        print(f"{len(picture_world.draw(args.pictures))} pictures")
        return 0
    checks = picture_world.count(args.place, picture_world.names_in(args.pictures), args.settings)
    lost = [name for name, ok in checks.items() if not ok]
    print(f"STAGE 그림을 벡터로: {len(checks) - len(lost)} of {len(checks)} pictures have the length one and the same place at every precision and beside others")
    print(fails("그림을 벡터로", lost))
    if lost:
        for part, at in (("asked", slice(0, -3)), ("kind", slice(-3, -2)), ("shape", slice(-2, -1))):
            print(f"  by {part} {dict(Counter(' '.join(name.split(' ')[at]) for name in lost))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
