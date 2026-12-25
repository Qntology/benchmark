#!/usr/bin/env python3
"""Count how far the values of logis-center's synthetic pages get, stage by stage, from a run of the app.

    python scripts/count_shop_pages.py RUN.log RESULT.jsonl PLAN.jsonl [--by lang] [--lost "필드에 배정"]
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import project_profile, scenario_run, shop_pages  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--by", choices=["kind", "lang", "theme", "shop"], default="kind")
    parser.add_argument("--lost", choices=(*shop_pages.PAGE_STAGES, *shop_pages.STAGES), help="list what was right before this stage and wrong after it")
    parser.add_argument("--although", default="", help="why a run that was not alone can be used all the same")
    parser.add_argument("--end", type=Path, help="a result file with the whole store after the last page (kind dump), when the result itself has none")
    args = parser.parse_args()
    log = args.log.read_text(encoding="utf-8", errors="replace")
    doubt = scenario_run.doubt(log)
    if doubt and not args.although:
        print(f"{doubt}\nSTOP")
        return 1
    if doubt:
        print(f"used although {doubt}\n  because {args.although}")
    repo = Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"])
    scorer = shop_pages.scorer_of(repo)
    pages, parts = shop_pages.load(repo, args.plan, scorer), shop_pages.by_task(log)
    read = {file: [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] for file in (args.result, args.end) if file}
    whole = next((row["items"] for rows in read.values() for row in rows if row.get("kind") == "dump"), [])
    saved, stores = shop_pages.kept([row for row in read[args.result] if row.get("kind") != "dump"], whole)
    judged = {stage: [0, 0] for stage in shop_pages.PAGE_STAGES}
    failed: dict[tuple[str, bool], list[str]] = collections.defaultdict(list)  # a stage of the pages, or of the values of detail pages
    for page in pages:
        for stage, rows in shop_pages.judge_page(page, parts.get(page.name, ""), saved.get(page.name, []), scorer, stores.get(page.name, [])).items():
            judged[stage][0] += sum(rows.values())
            judged[stage][1] += len(rows)
            failed[stage, False] += [f"{page.name} {name}" for name, ok in rows.items() if not ok]
            for name in (name for name, ok in rows.items() if stage == args.lost and not ok):
                number, _, field = name.partition(" ")
                print(f"  lost | {page.name} | {name} | {((page.rows or {}).get(number) or {}).get(field, '')}")
    for (stage, (passed, count)), means in zip(judged.items(), shop_pages.PAGE_MEANS):
        if count:
            print(f"STAGE {stage}: {passed} of {count} {means}")
            print(fails(stage, failed[stage, False]))
    pages = [page for page in pages if page.rows is None]
    if not pages:
        return 0
    total = {stage: [0, 0] for stage in shop_pages.STAGES}
    groups: dict[str, dict[str, list[int]]] = collections.defaultdict(lambda: {stage: [0, 0] for stage in shop_pages.STAGES})
    for page in pages:
        items = saved.get(page.name, [])
        record = (shop_pages.own_record(items, page.number, page.kind) or next((item["data"] for item in items if item.get("type") == page.kind), None)
                  or (items or [{}])[0].get("data") or shop_pages.own_record(stores.get(page.name, []), page.number, page.kind) or {})
        checks = shop_pages.follow(page, parts.get(page.name, ""), record, scorer)
        before = None
        for stage, rows in checks.items():
            for count in (total[stage], groups[{**page.groups, "kind": page.kind}[args.by]][stage]):
                count[0] += sum(rows.values())
                count[1] += len(rows)
            failed[stage, True] += [f"{page.name} {name}" for name, ok in rows.items() if not ok]
            if stage == args.lost:
                for name, ok in rows.items():
                    if not ok and (before or {}).get(name, True):
                        print(f"  lost | {page.name} | {name} | {page.shows.get(name, '(not on the page)')}")
            before = rows
    print(f"{len(pages)} detail pages, {sum(page.name in parts for page in pages)} in the log, {sum(not saved.get(page.name) and shop_pages.own_record(stores.get(page.name, []), page.number, page.kind) is None for page in pages)} left no record")
    for (stage, (passed, count)), means in zip(total.items(), shop_pages.MEANS):
        print(f"STAGE {stage}: {passed} of {count} {means}")
        print(fails(stage, failed[stage, True]))
    for name, stages in sorted(groups.items()):
        print(f"  {name}: " + ", ".join(f"{passed}/{count}" for passed, count in stages.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
