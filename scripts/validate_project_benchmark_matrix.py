#!/usr/bin/env python3
"""Cross-check: benchmark suites × Rust projects, task-level Rust-route coverage."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from benchloop.bridge.routing import load_routing  # noqa: E402
from benchloop.capabilities import routes_for_task, suite_task_ids  # noqa: E402

RUST_PROJECTS = ["premium-discount", "louis-vision", "logis-center"]


def main() -> int:
    routing = load_routing()
    errors: list[str] = []
    counts: dict[str, dict[str, int]] = {}

    for suite, entry in routing["suites"].items():
        ids = suite_task_ids(suite)
        covered = 0
        for task_id in ids:
            matches = routes_for_task(suite, task_id)
            if any(route["project"] in RUST_PROJECTS for route in matches):
                covered += 1
        counts[suite] = {project: sum(1 for r in entry["routes"] if r["project"] == project) for project in RUST_PROJECTS}
        print(f"{suite:<16} rust_route_coverage={covered}/{len(ids)}  "
              f"routes={', '.join(f'{p}={counts[suite][p]}' for p in RUST_PROJECTS)}")
        if suite != "osworld-v2.1" and covered != len(ids):
            errors.append(f"{suite}: {len(ids) - covered} tasks have no Rust route")

    print("\nproject × suite route count matrix (route count, not task coverage):")
    print(f"{'suite':<16} " + " ".join(f"{p:<16}" for p in RUST_PROJECTS))
    for suite in routing["suites"]:
        print(f"{suite:<16} " + " ".join(f"{counts[suite][p]:<16}" for p in RUST_PROJECTS))

    for project in RUST_PROJECTS:
        total = sum(1 for suite in routing["suites"].values() for route in suite["routes"] if route["project"] == project)
        if total == 0:
            errors.append(f"Rust project has no route at all: {project}")

    if errors:
        print("\nERRORS:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("\nproject benchmark matrix: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
