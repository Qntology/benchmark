#!/usr/bin/env python3
"""What the app makes of the lists of the synthetic shops: its rows, and the field of every column.

    python scripts/count_labels.py make LISTS.jsonl --layout list
    python scripts/count_lists.py LISTS.jsonl RUN.log [--by theme] [--lost]

The app may stop as soon as the columns have their fields (LOGIS_SYNTH_STOP_ON), so no language model has to answer.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import label_world, list_rows, scenario_run, shop_pages  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("lists", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("--by", choices=["theme", "truth_type", "lang", "shop"], default="theme")
    parser.add_argument("--lost", action="store_true", help="show the lists and columns that went wrong")
    args = parser.parse_args()
    log = args.log.read_text(encoding="utf-8", errors="replace")
    if doubt := scenario_run.doubt(log):
        print(f"{doubt}\nSTOP")
        return 1
    pages = {page["id"]: page for page in map(json.loads, args.lists.read_text(encoding="utf-8").splitlines())}
    seen = {name: part for name, part in shop_pages.by_task(log).items() if name in pages}
    groups: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    failed: dict[str, list[str]] = collections.defaultdict(list)
    for name, part in seen.items():
        page = pages[name]
        tally = groups[page[args.by]]
        kind, layout = shop_pages.kind_in(part), shop_pages.LAYOUT.search(part)
        tally.update({"languages right": shop_pages.language_in(part) == page["lang"].split("-")[0], "kinds": kind is not None, "kinds right": kind == page["truth_type"],
                      "layouts": layout is not None, "layouts right": layout is not None and layout.group(1) == "false"})
        rows = list_rows.rows_in(part, Path(page["path"]).read_text(encoding="utf-8"))
        found = list_rows.judge(page["rows"], rows)
        tally.update({"records": len(page["rows"]), "records right": sum(found["right"].values()), "lists": 1, "clean": bool(rows) and not found["strays"], "strays": found["strays"]})
        mapped = label_world.headers(part)
        tally.update(label_world.count_columns(page, mapped))
        failed["언어 알기"] += [name] * (shop_pages.language_in(part) != page["lang"].split("-")[0])
        failed["유형 정하기"] += [name] * (kind not in (None, page["truth_type"]))
        failed["목록과 상세"] += [name] * (layout is not None and layout.group(1) != "false")
        failed["행 나누기"] += [f"{name} {number}" for number, ok in found["right"].items() if not ok] + [f"{name} (other rows)"] * (not rows or bool(found["strays"]))
        failed["필드에 배정"] += [f"{name} {label}" for label, _, field in page["labels"] if field and field not in
                              {label_world.TWINS.get(other, other) for other, column in mapped.items() if column == label}]
        if args.lost and (not all(found["right"].values()) or found["strays"]):
            print(f"  lost | {name} | {len(rows)} rows for {len(page['rows'])} records, {sum(found['right'].values())} right, {found['strays']} are none | {rows[0][:70] if rows else '-'}")
        for label, _, field in page["labels"] if args.lost else []:
            got = [other for other, column in mapped.items() if column == label and label_world.TWINS.get(other) != field]
            if got != ([field] if field else []):
                print(f"  lost | {name} | {page['lang']} | {label} | {field or '-'} | {', '.join(got) or '-'}")
    for group, tally in sorted(groups.items()):
        print(f"  {group}: {tally['lists']} lists, {tally['records right']} of {tally['records']} records, {tally['strays']} rows that are none, "
              f"{tally['right']} of {tally['wanted']} columns, {tally['wrong']} wrong")
    total = sum(groups.values(), collections.Counter())
    print(f"{len(seen)} of {len(pages)} lists are in the log")
    print(f"STAGE 언어 알기: {total['languages right']} of {len(seen)} lists were read in their own language")
    print(fails("언어 알기", failed["언어 알기"]))
    if total["kinds"]:
        print(f"STAGE 유형 정하기: {total['kinds right']} of {total['kinds']} lists were judged to be of the right kind")
        print(fails("유형 정하기", failed["유형 정하기"]))
        print(f"STAGE 목록과 상세: {total['layouts right']} of {total['layouts']} lists were judged to be lists")
        print(fails("목록과 상세", failed["목록과 상세"]))
    print(f"STAGE 행 나누기: {total['records right'] + total['clean']} of {total['records'] + total['lists']} records stand in a row of their own and lists have no other rows")
    print(fails("행 나누기", failed["행 나누기"]))
    print(f"STAGE 필드에 배정: {total['right']} of {total['wanted']} columns of the lists got their own field")
    print(fails("필드에 배정", failed["필드에 배정"]))
    print(f"{total['wrong']} columns went to a wrong field, {total['free'] - total['left']} of them have none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
