#!/usr/bin/env python3
"""The world of vectors (louis-vision.encode): our own sentences in twelve languages, by every setting an app opens the encoder with, alone and in batches.

    python scripts/run_vector_world.py ask DRAFTS TEXTS.json
    python scripts/run_offline.py --repo LOUIS_VISION --log RUN.log -- vector_world.exe MODEL_DIR TEXTS.json FOLDER whole pyramid packed
    python scripts/run_vector_world.py count DRAFTS FOLDER [--settings whole pyramid packed]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import vector_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

STAGES = {"모델 열기": "vectors have the length one", "정밀도 바꾸기": "texts keep their place when the weights are made smaller",
          "글을 벡터로": "texts have the same place in a batch as alone"}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["ask", "count"])
    parser.add_argument("drafts", type=Path)
    parser.add_argument("place", type=Path)
    parser.add_argument("--settings", nargs="+", default=["whole", "pyramid", "packed"])
    args = parser.parse_args()
    asked = vector_world.texts(args.drafts)
    if args.what == "ask":
        args.place.write_text(json.dumps([text for _, text in asked], ensure_ascii=False), encoding="utf-8")
        print(f"{len(asked)} texts")
        return 0
    for stage, checks in vector_world.count(args.place, [name for name, _ in asked], args.settings).items():
        lost = [name for name, ok in checks.items() if not ok]
        print(f"STAGE {stage}: {len(checks) - len(lost)} of {len(checks)} {STAGES[stage]}")
        print(fails(stage, lost))
        by = Counter(name.split(" ")[0] for name in lost), Counter(next((word for word in name.split(" ") if len(word) == 2 and word not in ("in",)), "") for name in lost)
        if lost:
            print(f"  by setting {dict(by[0])}, by language {dict(by[1])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
