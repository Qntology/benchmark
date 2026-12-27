#!/usr/bin/env python3
"""Count at which stage logis-center's search loses the answers of its world.

    python scripts/count_search.py SEARCH.jsonl STORE.jsonl RUN.log [--by template|lang|data_lang] [--lost] [--shops komorebi,sorae]

An answer whose id begins with X belongs to the trade question R of the same name, asked while the app shows the shop.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import one_world  # noqa: E402  (the questions of the two shops that the world itself does not ask there)

from benchloop import project_profile, scenario_run, search_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def unknown(answers: list[dict[str, Any]], questions: dict[str, Any]) -> list[str]:
    """Answers to questions this counter has never heard of. The scorer leaves them out without a word: of 28 answered questions 22 were
    neither right nor wrong, and nothing said so."""
    asked = [answer["id"] for answer in answers if answer.get("kind", "search") == "search"]
    return [name for name in asked if ("R" + name[1:] if name.startswith("X") else name) not in questions]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("search", type=Path)
    parser.add_argument("store", type=Path, help="the run that filled the store, with its dump")
    parser.add_argument("log", type=Path)
    parser.add_argument("--by", choices=["template", "lang", "data_lang", "domain"])
    parser.add_argument("--lost", action="store_true")
    parser.add_argument("--shops", help="the shops one_world.py made the questions for, if they are not its usual two")
    args = parser.parse_args()
    log = args.log.read_text(encoding="utf-8", errors="replace")
    if doubt := scenario_run.doubt(log):
        print(f"{doubt}\nSTOP")
        return 1
    if args.shops:
        one_world.SHOPS = tuple(args.shops.split(","))
    folder = Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"]) / "SyntheticData" / "relational"
    sys.path.insert(0, str(folder))
    scorer = importlib.import_module("score_relational")
    import yaml
    questions = {question["id"]: question for question in [*yaml.safe_load((folder / "queries.yaml").read_text(encoding="utf-8")), *one_world.questions(folder)]}
    answers = [json.loads(line) for line in args.search.read_text(encoding="utf-8").splitlines()]
    if strange := unknown(answers, questions):
        print(f"{len(strange)} answered questions are not among the known ones: {', '.join(strange[:6])}. Say with --shops which shops they were asked for\nSTOP")
        return 1
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as room, contextlib.redirect_stdout(io.StringIO()):
        for elsewhere in (False, True):
            part = [{**answer, "id": "R" + answer["id"][1:]} if elsewhere else answer for answer in answers if answer["id"].startswith("X") == elsewhere]
            (Path(room) / "part.jsonl").write_text("\n".join(json.dumps(answer) for answer in part), encoding="utf-8")
            found = scorer.score_search(Path(room) / "part.jsonl", [args.store], fixed_relay=True, json_out=str(Path(room) / "rows.json"), queries=list(questions.values())) if part else []
            rows += [{**row, "id": "X" + row["id"][1:], "template": "X" + row["template"][1:], "asked_in": "commerce"} if elsewhere else row for row in found]
    questions |= {"X" + name[1:]: question for name, question in questions.items() if name.startswith("R")}
    relevant, logs = {name: question["relevant"] for name, question in questions.items()}, search_world.by_question(log)
    in_words = importlib.import_module("queries").MONTH
    months = {name: next(number for number in range(12, 0, -1) if in_words[question["lang"]](number) in question["query"])
              for name, question in questions.items() if question["template"] in ("C4", "C10")}
    print(f"{len(rows)} questions, {sum(row['mrr'] for row in rows) / max(1, len(rows)):.3f} mean reciprocal rank")
    for (stage, (right, total)), means in zip(search_world.judge(rows, relevant, logs, months).items(), search_world.MEANS):
        print(f"STAGE {stage}: {right} of {total} {means}")
        print(fails(stage, search_world.failed(rows, relevant, logs, months)[stage]))
    ties = [row for row in rows if "→" in row["kind"]]
    print(f"ACROSS: for {sum(search_world.went_across(logs.get(row['id'], '')) for row in ties)} of {len(ties)} questions that ask for a record over a tie the app went over one; for the others words found it, and a broken tie would not be seen")
    far = [row for row in rows if row["lang"] != row["data_lang"]]
    print(f"ANOTHER LANGUAGE: {sum(bool(row['hit1']) for row in far)} of {len(far)} questions in another language than the records show a right record first")
    if args.by:
        for group in sorted({row[args.by] for row in rows}):
            own = search_world.judge([row for row in rows if row[args.by] == group], relevant, logs, months)
            print(f"  {group}: " + ", ".join(f"{right}/{total}" for right, total in own.values()))
    for row in rows if args.lost else []:
        if not row["hit1"]:
            print(f"  lost | {row['id']} | {row['kind']} | {questions[row['id']]['query']} | understood {search_world.understood(logs.get(row['id'], ''))} | right {relevant[row['id']][:3]} | shown {row['top'][:3]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
