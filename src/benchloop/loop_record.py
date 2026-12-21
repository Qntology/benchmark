from __future__ import annotations

from typing import Any

from .loopcard import validate_loop_card


def build_loop_card(
    result: dict[str, Any],
    *,
    loop_id: str,
    hypothesis: str,
    changed_component: str,
    situation_topology: str,
    validation_track: str = "D",
    gate_result: str = "pending",
) -> dict[str, Any]:
    """Build a schema-valid loop card from a per-task result record."""
    levers = result.get("lever_ids") or []
    if len(levers) != 1:
        raise ValueError("loop card requires exactly one lever in the result")
    card: dict[str, Any] = {
        "loop_id": loop_id,
        "suite": result["suite"],
        "validation_track": validation_track,
        "owner_layer": result.get("owner_layer") or "HARNESS",
        "situation_topology": situation_topology,
        "hypothesis": hypothesis,
        "lever_ids": list(levers),
        "changed_component": changed_component,
        "eval_slice": {
            "task_id": result.get("task_id"),
            "run_id": result.get("run_id"),
        },
        "primary_metric": result.get("metric") or "official_score",
        "scoring_mode": result.get("scoring_mode") or "native_official",
        "gate": {
            "result": gate_result,
            "score": result.get("score"),
            "run_id": result.get("run_id"),
        },
        "route_id": result.get("route_id"),
        "project": result.get("project"),
        "ledger_prev": "GENESIS",
        "ledger_hash": "",
    }
    errors = validate_loop_card(card)
    if errors:
        raise ValueError("invalid loop card: " + "; ".join(errors))
    return card


def evaluate_gate(before: float, after: float, *, min_delta: float = 0.0) -> str:
    return "promoted" if after - before > min_delta else "rejected"
