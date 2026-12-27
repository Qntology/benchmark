#!/usr/bin/env python3
"""The world of eyes (premium-discount.eyesight): louis-vision's answers about its documents, right ones and wrong ones, judged by premium-discount's evaluator.

    python scripts/run_eyes_world.py EVALUATOR WORLD ANSWERS.jsonl     # WORLD: louis-vision/SyntheticData/diag
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import document_fields, eyes_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("world", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--show", type=int, default=0, help="so many of the lost rows with their values")
    args = parser.parse_args()
    found = document_fields.scorer(args.world.parents[1])(args.world, args.answers)
    agreed = {(row["id"], field): bool(ok) for row in found for field, ok in row["fields"].items()}
    rows = eyes_world.asked(document_fields.rows(args.world / "records.jsonl"), document_fields.rows(args.answers), agreed) + eyes_world.pairs()
    with tempfile.TemporaryDirectory() as room:
        said = eyes_world.ask(args.evaluator, rows, Path(room) / "rows.jsonl")
    lost = [row for row, judged in zip(rows, said, strict=True) if judged != row.judged]
    print(f"ANSWERS JUDGED {len(said)}")
    print(f"STAGE 문서 재기: {len(rows) - len(lost)} of {len(rows)} answers about documents were judged as the world knows them: right, wrong, missed or invented")
    print(fails("문서 재기", [row.name for row in lost]))
    kinds, wrong = (Counter(" ".join(row.name.split(" ")[:2]) if row.name.startswith(("pair", "made")) else row.name.split(" ")[0] for row in some) for some in (rows, lost))
    print("  " + ", ".join(f"{kind} {total - wrong[kind]}/{total}" for kind, total in kinds.items()))
    print(f"  wrong answers taken for right: {sum(judged == 'right' for row, judged in zip(rows, said) if row.judged != 'right')}")
    for row, judged in [(row, judged) for row, judged in zip(rows, said) if judged != row.judged][:args.show]:
        print(f"  lost | {row.name} | shown {row.shown!r} | answer {row.answer!r} | {row.judged}, but the evaluator says {judged}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
