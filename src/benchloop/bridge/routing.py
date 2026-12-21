from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT, load_manifests

ROUTING_PATH = REPO_ROOT / "contracts" / "project_routing_v1.json"
LEVER_IDS = {f"LE-{index:02d}" for index in range(1, 14)}


def load_routing(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else ROUTING_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def suite_routes(suite: str, path: Path | str | None = None) -> list[dict[str, Any]]:
    routing = load_routing(path)
    if suite not in routing["suites"]:
        raise KeyError(f"no routes for suite: {suite}")
    return routing["suites"][suite]["routes"]


def find_routes(
    suite: str,
    *,
    lever: str | None = None,
    project: str | None = None,
    path: Path | str | None = None,
) -> list[dict[str, Any]]:
    routes = suite_routes(suite, path)
    if lever is not None:
        routes = [route for route in routes if lever in route.get("lever_ids", [])]
    if project is not None:
        routes = [route for route in routes if route.get("project") == project]
    return routes


def validate_routing(routing: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    projects = set(routing.get("projects", {}))
    suite_names = set(load_manifests())
    route_ids: set[str] = set()
    for suite in routing.get("suites", {}):
        if suite not in suite_names:
            errors.append(f"unknown suite: {suite}")
    for suite, entry in routing.get("suites", {}).items():
        for route in entry.get("routes", []):
            rid = route.get("id")
            if not rid:
                errors.append(f"{suite}: route without id")
            elif rid in route_ids:
                errors.append(f"{suite}: duplicate route id {rid}")
            else:
                route_ids.add(rid)
            if route.get("project") not in projects:
                errors.append(f"{suite}: unknown project {route.get('project')!r}")
            for lever in route.get("lever_ids", []):
                if lever not in LEVER_IDS:
                    errors.append(f"{suite}: unknown lever {lever!r}")
    return errors
