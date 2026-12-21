#!/usr/bin/env python3
"""Re-check public benchmark task catalog coverage and report gated gaps."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    issues: list[str] = []

    mw = load("suites/mind2web2/task_catalog.json")
    mw_tasks = mw["tasks"]
    if len(mw_tasks) != 10:
        issues.append(f"mind2web2: expected 10 tasks, got {len(mw_tasks)}")
    if any(not t.get("task_description") for t in mw_tasks):
        issues.append("mind2web2: missing task_description")

    omw = load("suites/online-mind2web/task_catalog.json")
    omw_tasks = omw["tasks"]
    if len(omw_tasks) != 300:
        issues.append(f"online-mind2web: expected 300 tasks, got {len(omw_tasks)}")
    if len({t["id"] for t in omw_tasks}) != len(omw_tasks):
        issues.append("online-mind2web: duplicate task ids")
    if any(not t.get("instruction") for t in omw_tasks):
        issues.append("online-mind2web: missing instruction")

    ow = load("suites/osworld/task_catalog.json")
    ow_tasks = ow["tasks"]
    if len(ow_tasks) != 108 or ow.get("task_count") != 108:
        issues.append(f"osworld-v2.1: expected 108 tasks, got {len(ow_tasks)}")
    if len(ow.get("offline_tasks", [])) != ow.get("offline_count"):
        issues.append("osworld-v2.1: offline_tasks length mismatch")
    if any(not t.get("sha256") or not t.get("size") for t in ow_tasks):
        issues.append("osworld-v2.1: missing sha256/size")

    mc = load("suites/minecraft/task_catalog.json")
    if len(mc["tasks"]) != 12:
        issues.append(f"minecraft: expected 12 tasks, got {len(mc['tasks'])}")

    legacy = load("suites/osworld/legacy_examples_index.json")
    if len(legacy["tasks"]) != 369:
        issues.append(f"osworld legacy: expected 369, got {len(legacy['tasks'])}")

    print(f"mind2web2 dev: {len(mw_tasks)} (descriptions={sum(bool(t.get('task_description')) for t in mw_tasks)})")
    print(f"online-mind2web: {len(omw_tasks)} (unique ids={len({t['id'] for t in omw_tasks})})")
    print(f"osworld-v2.1: {len(ow_tasks)} (offline={ow.get('offline_count')})")
    print(f"osworld v1 legacy: {len(legacy['tasks'])}")
    print(f"minecraft: {len(mc['tasks'])}")
    print("")
    print("Gated / not yet included:")
    print("- OSWorld v2.1 task classes: instructions, setup, evaluator (HF xlangai/osworld_v2_tasks)")
    print("- Mind2Web 2 full dataset: 130 tasks (HF osunlp/Mind2Web-2); public dev only = 10")
    print("- Online-Mind2Web full dataset: HF osunlp/Online-Mind2Web (public human_label = task_id + instruction)")
    print("- OSWorld-local OSWL-01..07: unofficial local scenarios, not official OSWorld tasks")

    if issues:
        print("\nISSUES:")
        for issue in issues:
            print(f"- {issue}")
        return 1
    print("\ncoverage check: OK (public catalogs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
