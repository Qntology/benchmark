#!/usr/bin/env python3
"""Build per-suite/per-task capability tags (static classification)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> None:
    mw = load("suites/mind2web2/task_catalog.json")
    omw = load("suites/online-mind2web/task_catalog.json")
    osw = load("suites/osworld/task_catalog.json")
    oswl = load("suites/osworld-local/scenarios.json")
    mc = load("suites/minecraft/task_catalog.json")

    mc_overrides = {}
    for task in mc["tasks"]:
        track = task.get("track")
        if track == "vision":
            mc_overrides[task["id"]] = ["robot_simulation", "vision"]
        elif track == "evaluation":
            mc_overrides[task["id"]] = ["robot_simulation", "sds_verdict"]
        elif track == "isolation_distill":
            mc_overrides[task["id"]] = ["robot_simulation", "distill"]
        else:
            mc_overrides[task["id"]] = ["robot_simulation"]

    data = {
        "schema": "benchmark_task_capability_tags_v1",
        "reviewed_at": "2026-12-21",
        "method": "static desk-check; suite default + explicit overrides",
        "suites": {
            "mind2web2": {
                "default": ["nl_search", "doc_preprocess"],
                "overrides": {},
                "task_ids": [task["id"] for task in mw["tasks"]],
            },
            "online-mind2web": {
                "default": ["vision"],
                "overrides": {},
                "task_ids": [task["id"] for task in omw["tasks"]],
            },
            "osworld-v2.1": {
                "default": ["unclassified"],
                "overrides": {},
                "task_ids": [task["id"] for task in osw["tasks"]],
            },
            "osworld-local": {
                "default": ["app_e2e"],
                "overrides": {"OSWL-03": ["app_e2e", "nl_search"]},
                "task_ids": [task["id"] for task in oswl["scenarios"]],
            },
            "minecraft": {
                "default": ["robot_simulation"],
                "overrides": mc_overrides,
                "task_ids": [task["id"] for task in mc["tasks"]],
            },
        },
    }
    out = ROOT / "contracts" / "task_capability_tags_v1.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
