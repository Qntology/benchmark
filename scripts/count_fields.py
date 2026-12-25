#!/usr/bin/env python3
"""louis-vision's documents: draw them with other labels, and count the fields it reads.

    python scripts/count_fields.py draw WORLD [--drafts FOLDER --turn 0]     # the same documents, other labels
    python scripts/count_fields.py count WORLD EXTRACT.jsonl [--lost]        # EXTRACT comes from nn_docs_eval extract
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import document_fields, project_profile  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["draw", "count"])
    parser.add_argument("world", type=Path)
    parser.add_argument("answers", type=Path, nargs="?")
    parser.add_argument("--drafts", type=Path, help="LANG.json with other labels for every field")
    parser.add_argument("--turn", type=int, default=0)
    parser.add_argument("--lost", action="store_true")
    args = parser.parse_args()
    repo = Path(project_profile.load(ROOT / "projects")["louis-vision"]["repo"])
    if args.what == "draw":
        labels = document_fields.other_labels(args.drafts, args.turn) if args.drafts else None
        print(document_fields.draw(repo, args.world, labels), "documents", f"with other labels for {len(labels)} fields" if labels else "")
        return 0
    judged = document_fields.scorer(repo)
    found = document_fields.count(args.world, args.answers, judged)
    print(f"{args.world.name}: {found['fields'][0]} of {found['fields'][1]} fields right")
    print("STAGE 서식 알기: {} of {} documents were taken for the right kind".format(*found["kind"]))
    needed, clean = found["required"], found["clean"]
    print(f"STAGE 라벨을 필드로: {needed[0] + clean[0]} of {needed[1] + clean[1]} needed fields are right and documents have no field they do not show ({needed[0]} of {needed[1]}, {clean[0]} of {clean[1]})")
    if args.lost:
        print("lost", *(f"{name} {number}" for name, number in document_fields.lost(judged(args.world, args.answers)).most_common(30)), sep="\n  ")
        records = {row["doc_id"]: row for row in document_fields.rows(args.world / "records.jsonl")}
        print("said without being there", *document_fields.strays(records, document_fields.rows(args.answers))[:30], sep="\n  ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
