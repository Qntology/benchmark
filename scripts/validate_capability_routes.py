#!/usr/bin/env python3
"""Validate task capability tags against route capability_tags."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from benchloop.bridge.routing import load_routing, validate_routing  # noqa: E402
from benchloop.capabilities import (  # noqa: E402
    load_capability_taxonomy,
    load_task_capability_tags,
    routes_for_task,
    suite_task_ids,
    task_capability_tags,
)


def main() -> int:
    taxonomy = load_capability_taxonomy()
    tags_doc = load_task_capability_tags()
    routing = load_routing()
    valid_tags = set(taxonomy["capabilities"])
    errors = list(validate_routing(routing))

    for suite, entry in routing["suites"].items():
        for route in entry["routes"]:
            for tag in route.get("capability_tags", []):
                if tag not in valid_tags:
                    errors.append(f"{suite}/{route['id']}: unknown capability tag {tag!r}")

    for suite, entry in tags_doc["suites"].items():
        ids = suite_task_ids(suite)
        if set(ids) != set(entry.get("task_ids", [])):
            errors.append(f"{suite}: task_ids mismatch between tag file and catalog")
        declared = set(entry.get("default", []))
        for override in entry.get("overrides", {}).values():
            declared.update(override)
        for tag in declared:
            if tag not in valid_tags:
                errors.append(f"{suite}: unknown capability tag {tag!r}")
        covered = sum(1 for task_id in ids if routes_for_task(suite, task_id))
        print(f"{suite:<16} route_coverage={covered}/{len(ids)}")
        if suite != "osworld-v2.1" and covered != len(ids):
            errors.append(f"{suite}: {len(ids) - covered} tasks have no matching route")

    # Show capability gaps for the gated suite explicitly.
    if any(not routes_for_task("osworld-v2.1", task_id) for task_id in suite_task_ids("osworld-v2.1")):
        print("osworld-v2.1: 108/108 unclassified (instructions gated) — expected gap")

    if errors:
        print("\nERRORS:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("\ncapability route validation: OK (static desk-check)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
