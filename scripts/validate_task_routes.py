#!/usr/bin/env python3
"""Static desk-check: task catalogs ↔ project routing matrix."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.routing import validate_routing  # noqa: E402

CATALOGS = {
    "mind2web2": "suites/mind2web2/task_catalog.json",
    "online-mind2web": "suites/online-mind2web/task_catalog.json",
    "osworld-v2.1": "suites/osworld/task_catalog.json",
    "osworld-local": "suites/osworld-local/scenarios.json",
    "minecraft": "suites/minecraft/task_catalog.json",
}


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def task_ids(suite: str) -> list[str]:
    data = load(CATALOGS[suite])
    if suite == "osworld-local":
        return [item["id"] for item in data["scenarios"]]
    return [item["id"] for item in data["tasks"]]


def instruction_count(suite: str) -> int:
    data = load(CATALOGS[suite])
    if suite == "osworld-local":
        return sum(bool(item.get("title")) for item in data["scenarios"])
    if suite == "osworld-v2.1":
        return sum(bool(item.get("instruction")) for item in data["tasks"])
    if suite == "mind2web2":
        return sum(bool(item.get("task_description")) for item in data["tasks"])
    if suite == "online-mind2web":
        return sum(bool(item.get("instruction")) for item in data["tasks"])
    return sum(bool(item.get("axis")) for item in data["tasks"])


def main() -> int:
    routing = load("contracts/project_routing_v1.json")
    validation = load("contracts/task_route_validation_v1.json")
    errors = list(validate_routing(routing))

    if set(validation["suites"]) != set(routing["suites"]):
        errors.append("validation suites != routing suites")

    for suite, entry in validation["suites"].items():
        ids = task_ids(suite)
        id_set = set(ids)
        routes = {route["id"] for route in routing["suites"][suite]["routes"]}
        if entry["task_count"] != len(ids):
            errors.append(f"{suite}: task_count {entry['task_count']} != {len(ids)}")
        actual_instructions = instruction_count(suite)
        if entry["instruction_available"] != actual_instructions:
            errors.append(
                f"{suite}: instruction_available {entry['instruction_available']} != {actual_instructions}"
            )
        for route_id in entry.get("candidate_route_ids", []):
            if route_id not in routes:
                errors.append(f"{suite}: candidate route missing: {route_id}")
        for sample in entry.get("samples", []):
            if sample["task_id"] not in id_set:
                errors.append(f"{suite}: sample task missing: {sample['task_id']}")
            for route_id in sample.get("route_ids", []):
                if route_id not in routes:
                    errors.append(f"{suite}/{sample['task_id']}: route missing: {route_id}")
        print(
            f"{suite:<16} tasks={len(ids):<4} instructions={actual_instructions:<4} "
            f"samples={len(entry.get('samples', [])):<2} runtime={entry.get('runtime_validated')}"
        )

    if errors:
        print("\nERRORS:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("\ntask route validation: OK (static desk-check)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
