#!/usr/bin/env python3
"""Fetch the public OSWorld v2.1 showcase task metadata into the suite catalog.

The 108 official v2.1 task classes are gated, but the project publishes nine
showcase tasks (instruction, category, rubric, public agent runs) in
``taskShowcaseData.js``.  This script extracts that public task content so the
local scenario runner can reference real v2.1 tasks without the VM/gated
dataset.  It does not download gated task classes or assets.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "suites" / "osworld" / "showcase_catalog.json"
SOURCE_URL = "https://osworld-v2.xlang.ai/static/js/taskShowcaseData.js"


def _js_string(value: str) -> str:
    try:
        return json.loads(f'"{value}"')
    except json.JSONDecodeError:
        return value


def extract(js: str) -> list[dict]:
    """Extract the task objects from the showcase JS with a small scanner."""
    marker = "instruction:"
    tasks: list[dict] = []
    for match in re.finditer(r'id:\s*"(\d{3})"', js):
        start = js.rfind("{", 0, match.start())
        if start < 0:
            continue
        depth = 0
        end = None
        for index in range(start, len(js)):
            char = js[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None:
            continue
        block = js[start:end]
        if marker not in block:
            continue

        def field(name: str) -> str | None:
            found = re.search(rf'{name}:\s*"((?:[^"\\]|\\.)*)"', block)
            return found.group(1) if found else None

        task_id = field("id")
        instruction = field("instruction")
        if not task_id or not instruction:
            continue
        rubric_match = re.search(r"rubric:\s*TASK_RUBRICS\[\"(\d{3})\"\]", block)
        rubric_id = rubric_match.group(1) if rubric_match else task_id
        rubric = extract_rubric(js, rubric_id)
        tasks.append(
            {
                "id": task_id,
                "title": field("title"),
                "short_title": field("shortTitle"),
                "instruction": _js_string(instruction),
                "category": field("category"),
                "rubric": rubric,
            }
        )
    unique = {task["id"]: task for task in tasks}
    return [unique[key] for key in sorted(unique)]


def extract_rubric(js: str, task_id: str) -> dict | None:
    table = re.search(r"TASK_RUBRICS\s*=\s*\{", js)
    if not table:
        return None
    table_start = table.end() - 1
    depth = 0
    table_end = None
    for index in range(table_start, len(js)):
        char = js[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                table_end = index + 1
                break
    if table_end is None:
        return None
    table_block = js[table_start:table_end]
    match = re.search(rf'["\']{task_id}["\']\s*:\s*\{{', table_block)
    if not match:
        return None
    start = match.end() - 1
    depth = 0
    end = None
    for index in range(start, len(table_block)):
        char = table_block[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end = index + 1
                break
    if end is None:
        return None
    block = table_block[start:end]
    summary = re.search(r'["\']?summary["\']?\s*:\s*"((?:[^"\\]|\\.)*)"', block)
    items = []
    for item_match in re.finditer(r'\{\s*["\']id["\']\s*:\s*"([^"]+)"', block):
        item_start = item_match.start()
        item_depth = 0
        item_end = None
        for index in range(item_start, len(block)):
            char = block[index]
            if char == "{":
                item_depth += 1
            elif char == "}":
                item_depth -= 1
                if item_depth == 0:
                    item_end = index + 1
                    break
        if item_end is None:
            continue
        item_block = block[item_start:item_end]

        def item_field(name: str) -> str | None:
            found = re.search(
                rf'["\']?{name}["\']?\s*:\s*"((?:[^"\\]|\\.)*)"', item_block
            )
            return _js_string(found.group(1)) if found else None

        weight = re.search(r'["\']?weight["\']?\s*:\s*([0-9.]+)', item_block)
        items.append(
            {
                "id": item_field("id"),
                "kind": item_field("kind"),
                "title": item_field("title"),
                "description": item_field("description"),
                "weight": float(weight.group(1)) if weight else None,
                "effect": item_field("effect"),
            }
        )
    return {
        "summary": _js_string(summary.group(1)) if summary else None,
        "items": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=SOURCE_URL)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    js = urllib.request.urlopen(args.url, timeout=60).read().decode("utf-8")
    tasks = extract(js)
    if not tasks:
        raise SystemExit("no showcase tasks found")
    document = {
        "schema": "osworld_v21_showcase_catalog_v1",
        "suite": "osworld-v2.1",
        "official": False,
        "source": {
            "url": args.url,
            "release": "osworld-v2.1",
            "note": (
                "Public showcase metadata only; the 108 official task classes "
                "remain gated in xlangai/osworld_v2_tasks."
            ),
        },
        "task_count": len(tasks),
        "tasks": tasks,
    }
    args.out.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out}: {len(tasks)} showcase tasks")


if __name__ == "__main__":
    main()