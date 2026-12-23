#!/usr/bin/env python3
"""Compare a baseline and a candidate on held-out cases and record the decision.

Score files are ``{"case id": score in [0,1]}``.  A ladder_observer report from
louis-vision (``runs[].seed`` / ``score_pct``) is accepted as it is.

    python scripts/run_improvement_loop.py --probe minecraft-128 --project louis-vision \
        --baseline old.json --candidate new.json --change "carry stations" \
        --guard minecraft-32=old32.json,new32.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.improvement_loop import DEFAULT_LEDGER, decide, read_loops, record_loop  # noqa: E402


def load_scores(path: str) -> dict[str, float]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("runs"), list):
        where = f"size{data.get('size', 0)}-budget{data.get('budget')}"
        return {f"{where}-seed{run['seed']}": run["score_pct"] / 100.0 for run in data["runs"]}
    return {str(case): float(score) for case, score in data.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", required=True)
    parser.add_argument("--project", required=True, choices=["premium-discount", "louis-vision", "logis-center", "benchmark"])
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--dev", help="score file of the cases used while developing")
    parser.add_argument("--guard", action="append", default=[], metavar="NAME=OLD,NEW")
    parser.add_argument("--average-guard", action="append", default=[], metavar="NAME=OLD,NEW",
                        help="for games of chance: the average must not drop by more than --margin")
    parser.add_argument("--margin", type=float, default=0.03)
    parser.add_argument("--min-gain", type=float, default=0.0)
    parser.add_argument("--change", required=True)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    def pairs(items: list[str]) -> dict[str, tuple[dict[str, float], dict[str, float]]]:
        out = {}
        for item in items:
            name, files = item.split("=", 1)
            old, new = files.split(",", 1)
            out[name] = (load_scores(old), load_scores(new))
        return out

    record = decide(
        probe=args.probe, project=args.project, baseline=load_scores(args.baseline),
        candidate=load_scores(args.candidate), dev_cases=load_scores(args.dev) if args.dev else (),
        guards=pairs(args.guard), average_guards=pairs(args.average_guard), margin=args.margin, min_gain=args.min_gain, history=read_loops(args.ledger))
    if not args.dry_run:
        record = record_loop(record, change=args.change, ledger=args.ledger)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
