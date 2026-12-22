from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .loopcard import validate_loop_card
from .manifest import REPO_ROOT

RUN_EVENTS_PATH = REPO_ROOT / "ledger" / "run_events.jsonl"
RUN_EVENT_STATUSES = {
    "passed",
    "failed",
    "error",
    "blocked",
    "scored",
    "unscored_env_error",
}


def record_execution(
    event: dict[str, Any],
    *,
    path: Path | str | None = None,
) -> dict[str, Any]:
    """Append one normalized execution event to the L0-L3 run-event ledger.

    L4/L5/OFFICIAL_LOOP_R events that change an agent, preprocessor or Rust
    lever should additionally become a hash-chained loop card via
    ``build_loop_card`` + ``append_card``.  This function is the common entry
    point that keeps the two tiers linked by ``run_id``/``task_id``.
    """
    required = ("suite", "task_id", "status", "scoring_tier")
    missing = [field for field in required if field not in event]
    if missing:
        raise ValueError("run event missing fields: " + ", ".join(missing))
    if event["status"] not in RUN_EVENT_STATUSES:
        raise ValueError(f"invalid run event status: {event['status']!r}")
    payload = {
        "schema": "benchmark_run_event_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        **event,
    }
    payload.setdefault("official", False)
    payload.setdefault("official_score", None)
    destination = Path(path) if path is not None else RUN_EVENTS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return payload


def read_run_events(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else RUN_EVENTS_PATH
    if not source.exists():
        return []
    return [
        json.loads(line)
        for line in source.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_loop_card(
    result: dict[str, Any],
    *,
    loop_id: str,
    hypothesis: str,
    changed_component: str,
    situation_topology: str,
    validation_track: str = "D",
    gate_result: str = "pending",
    scoring_tier: str | None = None,
    schema_version: str = "1.2",
    generation: int = 0,
    runtime_profile: dict[str, Any] | None = None,
    effective_crate_pins: dict[str, Any] | None = None,
    freeze_id: str | None = None,
    eval_hygiene: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    distill_isolation: dict[str, Any] | None = None,
    artifact_bundle_sha256: str | None = None,
    prev_card_sha256: str | None = None,
    card_sha256: str | None = None,
    first_blocking_critical_node: str | None = None,
    eval_reference_date: str | None = None,
    judge_calibration: dict[str, Any] | None = None,
    statistical_gate: dict[str, Any] | None = None,
    rust_pin_manifest: str | None = None,
    reproducibility_locks: dict[str, Any] | None = None,
    postmortem_id: str | None = None,
    debt_ids: list[str] | None = None,
    upstream_patches: list[str] | None = None,
) -> dict[str, Any]:
    """Build a schema-valid loop card from a per-task result record."""
    levers = result.get("lever_ids") or []
    if len(levers) != 1:
        raise ValueError("loop card requires exactly one lever in the result")
    card: dict[str, Any] = {
        "schema_version": schema_version,
        "generation": generation,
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
    optional = {
        "scoring_tier": scoring_tier,
        "runtime_profile": runtime_profile,
        "effective_crate_pins": effective_crate_pins,
        "freeze_id": freeze_id,
        "eval_hygiene": eval_hygiene,
        "metrics": metrics,
        "distill_isolation": distill_isolation,
        "artifact_bundle_sha256": artifact_bundle_sha256,
        "prev_card_sha256": prev_card_sha256,
        "card_sha256": card_sha256,
        "first_blocking_critical_node": first_blocking_critical_node,
        "eval_reference_date": eval_reference_date,
        "judge_calibration": judge_calibration,
        "statistical_gate": statistical_gate,
        "rust_pin_manifest": rust_pin_manifest,
        "reproducibility_locks": reproducibility_locks,
        "postmortem_id": postmortem_id,
        "debt_ids": debt_ids,
        "upstream_patches": upstream_patches,
    }
    for key, value in optional.items():
        if value is not None:
            card[key] = value
    errors = validate_loop_card(card)
    if errors:
        raise ValueError("invalid loop card: " + "; ".join(errors))
    return card


def evaluate_gate(before: float, after: float, *, min_delta: float = 0.0) -> str:
    return "promoted" if after - before > min_delta else "rejected"
