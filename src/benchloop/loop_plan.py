from __future__ import annotations

from typing import Any

from .capabilities import routes_for_task, task_capability_tags


def build_loop_plan(suite: str, task_id: str) -> dict[str, Any]:
    """Draft a loop plan: task → capability tags → routes → levers."""
    tags = task_capability_tags(suite, task_id)
    routes = routes_for_task(suite, task_id)
    levers = sorted({lever for route in routes for lever in route.get("lever_ids", [])})
    owner_layers = sorted({route.get("owner_layer") for route in routes if route.get("owner_layer")})
    return {
        "suite": suite,
        "task_id": task_id,
        "capability_tags": tags,
        "candidate_routes": [
            {
                "route_id": route["id"],
                "project": route["project"],
                "lever_ids": route.get("lever_ids", []),
                "owner_layer": route.get("owner_layer"),
                "interface": route.get("interface"),
                "status": route.get("status"),
            }
            for route in routes
        ],
        "levers": levers,
        "owner_layers": owner_layers,
    }
