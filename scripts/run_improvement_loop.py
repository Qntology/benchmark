#!/usr/bin/env python3
"""Compare a baseline and a candidate on held-out cases and record the decision.

Score files are ``{"case id": score in [0,1]}``.  A ladder_observer report from
louis-vision (``runs[].seed`` / ``score_pct``) is accepted as it is.

    python scripts/run_improvement_loop.py --probe minecraft-128 --project louis-vision \
        --baseline old.json --candidate new.json --change "carry stations" \
        --guard minecraft-32=old32.json,new32.json --slices languages.json --round rounds/louis-vision.act-R002.json

A decision is only recorded with a round card that passes ``check_round.py decide`` and when premium-discount's
judge comes to the same result. ``--slices`` is ``{"case id": "language, kind of page …"}``: no slice may get worse.
``--groups`` is ``{"case id": "site, passage, map …"}`` and is needed when the benchmark says its cases move together.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from benchloop import judge, ring  # noqa: E402
from benchloop.improvement_loop import DEFAULT_LEDGER, agree, decide, needs_groups, read_loops, record_loop  # noqa: E402
from benchloop.loop_state import World  # noqa: E402
from benchloop.round_card import HOLDOUT_USED, frozen, mark_used, sha256, used_before  # noqa: E402
from check_round import check_file  # noqa: E402


def load_scores(path: str) -> dict[str, float]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("runs"), list):
        where = f"size{data.get('size', 0)}-budget{data.get('budget')}"
        return {f"{where}-seed{run['seed']}": run["score_pct"] / 100.0 for run in data["runs"]}
    return {str(case): float(score) for case, score in data.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", required=True)
    parser.add_argument("--project", required=True, choices=["premium-discount", "louis-vision", "logis-center", "benchmark"],
                        help="benchmark: the way the three are put together was changed")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--dev", help="score file of the cases used while developing")
    parser.add_argument("--guard", action="append", default=[], metavar="NAME=OLD,NEW")
    parser.add_argument("--average-guard", action="append", default=[], metavar="NAME=OLD,NEW",
                        help="for games of chance: the average must not drop by more than --margin")
    parser.add_argument("--margin", type=float, default=0.03)
    parser.add_argument("--min-gain", type=float, default=0.0)
    parser.add_argument("--slices", type=Path, help="JSON file naming the slice of every case")
    parser.add_argument("--groups", type=Path, help="JSON file naming what moves together with every case: the site of a page, the passage of a question")
    parser.add_argument("--change", required=True)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--round", type=Path, help="round card; needed unless --dry-run")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    card = None
    if not args.dry_run:
        if args.round is None:
            parser.error("--round is needed to record a decision (see scripts/check_round.py)")
        world = World(ROOT)
        card, problems = check_file(args.round, "decide", world)
        problems += needs_groups(args.probe, bool(args.groups), world.benchmarks)
        if card.get("project") != args.project:
            problems.append(f"the card is about {card.get('project')}, not {args.project}")
        if card.get("benchmark") != args.probe:
            problems.append(f"the card is about {card.get('benchmark')}, not {args.probe}")
        freeze = frozen(card)
        if freeze:
            since = datetime.fromisoformat(freeze["at"]).timestamp()
            problems += [f"{file} was written before the card was frozen" for file in (args.baseline, args.candidate) if Path(file).stat().st_mtime < since]
        for loop_id, n in used_before(str(card.get("data")), load_scores(args.baseline), args.ledger.parent / HOLDOUT_USED.name).items():
            problems.append(f"{n} of the held-out cases already decided {loop_id}; use others")
        if problems:
            parser.error("the round may not be decided:\n- " + "\n- ".join(problems))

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
    if record["decision"] in ("adopt", "reject"):
        question = {"ask": "gain", "before": load_scores(args.baseline), "after": load_scores(args.candidate), "min_gain": args.min_gain,
                    "slice": json.loads(args.slices.read_text(encoding="utf-8")) if args.slices else {},
                    "group": json.loads(args.groups.read_text(encoding="utf-8")) if args.groups else {}}
        for name, one in zip(("judge", "judge_before"), ring.both_judges(ROOT, judge.program())):
            record = agree(record, judge.ask([question], one)[0], sha256(one), name)
    if card is not None:
        record["round"] = {"card": args.round.resolve().relative_to(ROOT).as_posix(), "stage": card["change"]["stage"], "files": card["change"]["files"], "program_sha256": card["answers"]["sha256"]}
        record = record_loop(record, change=args.change, ledger=args.ledger)
        if record["decision"] in ("adopt", "reject"):
            mark_used(card["data"], load_scores(args.baseline), record["loop_id"], args.ledger.parent / HOLDOUT_USED.name)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
