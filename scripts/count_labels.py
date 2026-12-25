#!/usr/bin/env python3
"""Which label names which field, on the synthetic shops: make the pages, then count what an app or premium-discount gets right.

    python scripts/count_labels.py make PLAN.jsonl                                       # the pages as they are
    python scripts/count_labels.py make PLAN.jsonl --names DRAFTS --folder PAGES --turn 1  # with other labels
    python scripts/count_labels.py count PLAN.jsonl TABLES.jsonl [--program P] [--way together] [--langs en,de]
    python scripts/count_labels.py make LISTS.jsonl --layout list                          # the lists and their columns

TABLES come from logis-center (``synthetic_eval::label_tables``). Without ``--program`` the app's own assignment counts.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import label_world, project_profile  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

TOPS = {"usual": "기준선 쌓기", "centred": "이중 중심화", "hubs": "허브 누르기"}


def rows(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def count(tables: list[dict], pages: dict[str, dict], placed: dict[str, list[int | None]], name: str, stage: str = "") -> None:
    asked = [(table, label_world.truth(table, pages[table["id"]]), {table["fields"][f]: h for f, h in enumerate(placed[table["id"]]) if h is not None}) for table in tables]
    got = label_world.total(label_world.count(*one) for one in asked)
    print(f"  {name}: {got['right']} of {got['wanted']} right, {got['wrong']} wrong, {got['left']} of {got['free']} others left alone")
    if stage:
        print(f"STAGE {stage}: {got['right']} of {got['wanted']} fields got their own label")
        print(fails(stage, [f"{one[0]['id']} {name}" for one in asked for name in label_world.missed(*one)]))


def sure(tables: list[dict], pages: dict[str, dict], answers: dict[str, dict], way: str) -> None:
    """How far a way can tell its good answers from its bad ones: the surest answers of all pages, by their lead over the next field."""
    found, wanted = [], 0
    for table in tables:
        right, answer = label_world.truth(table, pages[table["id"]]), answers[table["id"]]
        wanted += len({name for name in right if name and name in table["fields"]})
        for name, column, how_sure in zip(table["fields"], answer["placed"][way], answer["sure"][way], strict=True):
            if column is not None and label_world.TWINS.get(name) != right[column]:
                found.append((how_sure[1], right[column] == name))
    passed, asked = label_world.surest(found, wanted)
    print(f"STAGE 모르면 기권: {passed} of {asked} surest answers are right ({len(found)} answers were given)")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["make", "count"])
    parser.add_argument("plan", type=Path)
    parser.add_argument("tables", type=Path, nargs="?")
    parser.add_argument("--names", type=Path, help="drafts of other labels: LANG-KIND.json with a list of names for each field")
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--turn", type=int, default=0)
    parser.add_argument("--program", type=Path, help="premium-discount's place_labels")
    parser.add_argument("--way", default="together")
    parser.add_argument("--langs", default="")
    parser.add_argument("--layout", choices=["detail", "list"], default="detail")
    args = parser.parse_args()
    if args.what == "make":
        repo = Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"])
        pages = label_world.renamed(repo, args.names, args.folder, args.turn, args.layout) if args.names else label_world.pages(repo, layout=args.layout)
        print(label_world.write_plan(pages, args.plan), "pages")
        return 0
    pages = {page["id"]: page for page in rows(args.plan)}
    tables = [table for table in rows(args.tables) if not args.langs or pages[table["id"]]["lang"] in args.langs.split(",")]
    print(f"{len(tables)} pages, {len({pages[table['id']]['lang'] for table in tables})} languages, {len({(pages[table['id']]['lang'], label) for table in tables for label in table['labels']})} different labels")
    if not args.program:
        count(tables, pages, {table["id"]: table["assigned"] for table in tables}, "the app", "필드에 배정")
        return 0
    run = subprocess.run([str(args.program), str(args.tables)], capture_output=True, encoding="utf-8", check=True)
    answers = {answer["id"]: answer for answer in map(json.loads, run.stdout.splitlines())}
    for way in ("own", *TOPS):
        hits = [(f"{table['id']} {label}", ok) for table in tables for label, ok in label_world.on_top(table, label_world.truth(table, pages[table["id"]]), answers[table["id"]]["top"][way])]
        print(f"{'STAGE ' + TOPS[way] if way in TOPS else '  no correction'}: {sum(ok for _, ok in hits)} of {len(hits)} labels have their own field on top")
        if way in TOPS:
            print(fails(TOPS[way], [name for name, ok in hits if not ok]))
    for way in answers[tables[0]["id"]]["placed"]:
        count(tables, pages, {name: answer["placed"][way] for name, answer in answers.items()}, way, "하나씩 배정" if way == args.way else "")
    sure(tables, pages, answers, args.way)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
