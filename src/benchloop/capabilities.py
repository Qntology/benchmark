from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .bridge.routing import load_routing
from .manifest import REPO_ROOT
from .scenarios import load_scenarios
from .tasks import load_catalog

TAXONOMY_PATH = REPO_ROOT / "contracts" / "capability_taxonomy_v1.json"
TASK_TAGS_PATH = REPO_ROOT / "contracts" / "task_capability_tags_v1.json"


def load_capability_taxonomy(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else TAXONOMY_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def load_task_capability_tags(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else TASK_TAGS_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def suite_task_ids(suite: str) -> list[str]:
    if suite == "osworld-local":
        return [scenario["id"] for scenario in load_scenarios()]
    return [task["id"] for task in load_catalog(suite)["tasks"]]


def task_capability_tags(suite: str, task_id: str) -> list[str]:
    suites = load_task_capability_tags()["suites"]
    if suite not in suites:
        raise KeyError(f"no task capability tags for suite: {suite}")
    entry = suites[suite]
    if task_id not in entry.get("task_ids", []):
        raise KeyError(f"unknown task for {suite}: {task_id}")
    return list(entry.get("overrides", {}).get(task_id, entry.get("default", [])))


def routes_for_task(suite: str, task_id: str) -> list[dict[str, Any]]:
    """Return routes whose capability_tags intersect the task's capability tags."""
    tags = set(task_capability_tags(suite, task_id))
    routing = load_routing()
    if suite not in routing["suites"]:
        raise KeyError(f"no routes for suite: {suite}")
    return [
        route
        for route in routing["suites"][suite]["routes"]
        if tags & set(route.get("capability_tags", []))
    ]
