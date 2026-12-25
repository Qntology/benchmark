#!/usr/bin/env python3
"""benchmark.mind2web1-elements: what each leg gives, and the scores of every way for weigh_ways.py.

    python scripts/count_elements.py FEATURES.json OUT
    python scripts/weigh_ways.py words=OUT/words.json meaning=OUT/meaning.json both=OUT/both.json --chosen both
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import element_ways  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("features", type=Path, help="written by scripts/run_mind2web1_rerank.py")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    features = json.loads(args.features.read_text(encoding="utf-8"))["features"]
    args.out.mkdir(parents=True, exist_ok=True)
    for way in element_ways.WAYS:
        (args.out / f"{way}.json").write_text(json.dumps(element_ways.scores(features, way)), encoding="utf-8")
    for leg, checks in element_ways.by_leg(features).items():
        print(f"STAGE {leg}: {sum(checks.values())} of {len(checks)} actions have a right element among the first {element_ways.NEAR}")
        print(fails(leg, [name for name, ok in checks.items() if not ok]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
