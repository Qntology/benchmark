from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .ledger import LEDGER_PATH, append_card as _append_card
from .loopcard import normalize_scoring_tier, validate_loop_card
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
LOOP_CARD_SCORING_TIERS = {
    "L4_CALIBRATED_SIM",
    "L5_CALIBRATED_JUDGE",
    "OFFICIAL_LOOP_R",
}
DEFAULT_RESULT_TIERS = {
    "mind2web2": "L1_SCHEMA_DET",
    "online-mind2web": "L2_REPLAY_FUNC",
    "osworld-v2.1": "L3_APP_HARNESS",
    "osworld-local": "L3_APP_HARNESS",
    "minecraft": "L2_REPLAY_FUNC",
}
RESULT_EVENT_FIELDS = (
    "suite",
    "task_id",
    "run_id",
    "route_id",
    "project",
    "lever_ids",
    "owner_layer",
    "capability_tags",
    "status",
    "score",
    "metric",
    "scoring_mode",
    "official",
    "official_score",
)


def _normalize_event(
    event: dict[str, Any],
    *,
    default_tier: str | None = None,
) -> dict[str, Any]:
    required = ("suite", "task_id", "status", "scoring_tier")
    missing = [field for field in required if field not in event or event[field] is None]
    if default_tier is not None and "scoring_tier" in missing:
        missing.remove("scoring_tier")
    if missing:
        raise ValueError("run event missing fields: " + ", ".join(missing))
    if event["status"] not in RUN_EVENT_STATUSES:
        raise ValueError(f"invalid run event status: {event['status']!r}")
    tier = event.get("scoring_tier") if event.get("scoring_tier") is not None else default_tier
    normalized_tier = normalize_scoring_tier(tier)
    if normalized_tier is None:
        raise ValueError(f"invalid scoring tier: {tier!r}")

    payload = {
        "schema": "benchmark_run_event_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        **event,
    }
    payload["scoring_tier"] = normalized_tier
    payload.setdefault("official", False)
    payload.setdefault("official_score", None)
    if payload["status"] == "unscored_env_error":
        # Environment errors are unscored, not zero. Never fabricate an
        # official score or collapse the row into a numeric zero.
        payload["score"] = None
        payload["official"] = False
        payload["official_score"] = None
    return payload


def record_execution(
    event: dict[str, Any],
    *,
    path: Path | str | None = None,
) -> dict[str, Any]:
    """Append one normalized execution event to the L0-L3 run-event ledger.

    L4/L5/OFFICIAL_LOOP_R events that change an agent, preprocessor or Rust
    lever should additionally become a hash-chained loop card via
    ``build_loop_card`` + ``append_loop_card`` (or ``record_loop_execution``).
    This function is the common entry point that keeps the two tiers linked by
    ``run_id``/``task_id``.
    """
    payload = _normalize_event(event)
    destination = Path(path) if path is not None else RUN_EVENTS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return payload


def run_events_path_for(
    legacy_path: Path | str | None = None,
    *,
    run_events_path: Path | str | None = None,
) -> Path:
    """Resolve the run-event destination while preserving temp-path isolation.

    Callers that pass an explicit temp legacy JSONL path get a sibling
    ``run_events.jsonl`` instead of writing into the repository ledger.  The
    default legacy ledger path resolves to ``ledger/run_events.jsonl``.
    """
    if run_events_path is not None:
        return Path(run_events_path)
    if legacy_path is None:
        return RUN_EVENTS_PATH
    legacy = Path(legacy_path)
    try:
        if legacy.resolve() == RUN_EVENTS_PATH.resolve():
            return RUN_EVENTS_PATH
    except OSError:
        pass
    return legacy.parent / "run_events.jsonl"


def loop_cards_path_for(
    legacy_path: Path | str | None = None,
    *,
    ledger_path: Path | str | None = None,
) -> Path:
    """Resolve the loop-card destination while preserving temp-path isolation."""
    if ledger_path is not None:
        return Path(ledger_path)
    if legacy_path is None:
        return LEDGER_PATH
    legacy = Path(legacy_path)
    try:
        if legacy.resolve() == LEDGER_PATH.resolve():
            return LEDGER_PATH
    except OSError:
        pass
    return legacy.parent / "loop_cards.jsonl"


def result_to_execution_event(
    result: dict[str, Any],
    *,
    default_tier: str | None = None,
) -> dict[str, Any] | None:
    """Convert a legacy per-task result row into a run-event payload.

    Returns ``None`` when the row lacks the minimum fields needed for a
    validated run event; legacy standalone result ledgers remain writable in
    that case without inventing suite/task identifiers.
    """
    if not isinstance(result, dict):
        return None
    suite = result.get("suite")
    task_id = result.get("task_id")
    status = result.get("status")
    if not isinstance(suite, str) or not suite:
        return None
    if not isinstance(task_id, str) or not task_id:
        return None
    if not isinstance(status, str) or status not in RUN_EVENT_STATUSES:
        return None
    tier = result.get("scoring_tier") or default_tier or DEFAULT_RESULT_TIERS.get(suite, "L1_SCHEMA_DET")
    event: dict[str, Any] = {}
    for field in RESULT_EVENT_FIELDS:
        if field in result:
            event[field] = result[field]
    event.setdefault("suite", suite)
    event.setdefault("task_id", task_id)
    event.setdefault("status", status)
    event["scoring_tier"] = tier
    event.setdefault("official", False)
    event.setdefault("official_score", None)
    return event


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
    if scoring_tier is None:
        scoring_tier = result.get("scoring_tier")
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


def append_loop_card(
    result: dict[str, Any],
    *,
    loop_id: str,
    hypothesis: str,
    changed_component: str,
    situation_topology: str,
    path: Path | str | None = None,
    ledger_path: Path | str | None = None,
    **card_kwargs: Any,
) -> dict[str, Any]:
    """Build, validate and hash-chain one loop card into the ledger.

    ``path``/``ledger_path`` select the destination ledger file (defaults to
    ``ledger/loop_cards.jsonl``).  The card is validated against the v1.2
    schema before appending and again after ``ledger.append_card`` fills in the
    hash chain fields.
    """
    destination = (
        Path(ledger_path)
        if ledger_path is not None
        else Path(path)
        if path is not None
        else LEDGER_PATH
    )
    if "scoring_tier" not in card_kwargs and result.get("scoring_tier") is not None:
        card_kwargs["scoring_tier"] = result["scoring_tier"]
    card = build_loop_card(
        result,
        loop_id=loop_id,
        hypothesis=hypothesis,
        changed_component=changed_component,
        situation_topology=situation_topology,
        **card_kwargs,
    )
    appended = _append_card(card, destination)
    errors = validate_loop_card(appended)
    if errors:
        raise ValueError("invalid appended loop card: " + "; ".join(errors))
    return appended


def append_validated_loop_card(
    card: dict[str, Any],
    *,
    path: Path | str | None = None,
    ledger_path: Path | str | None = None,
) -> dict[str, Any]:
    """Validate a pre-built loop card and append it through the ledger chain."""
    destination = (
        Path(ledger_path)
        if ledger_path is not None
        else Path(path)
        if path is not None
        else LEDGER_PATH
    )
    candidate = dict(card)
    candidate["ledger_prev"] = "GENESIS"
    candidate["ledger_hash"] = ""
    errors = validate_loop_card(candidate)
    if errors:
        raise ValueError("invalid loop card: " + "; ".join(errors))
    appended = _append_card(card, destination)
    errors = validate_loop_card(appended)
    if errors:
        raise ValueError("invalid appended loop card: " + "; ".join(errors))
    return appended


def record_loop_execution(
    event: dict[str, Any],
    *,
    loop_id: str,
    hypothesis: str,
    changed_component: str,
    situation_topology: str,
    run_events_path: Path | str | None = None,
    ledger_path: Path | str | None = None,
    **card_kwargs: Any,
) -> dict[str, Any]:
    """Record an execution event and hash-chain high-tier levered executions.

    L4/L5/OFFICIAL_LOOP_R events carrying exactly one lever become a validated
    v1.2 loop card in ``ledger/loop_cards.jsonl``; lower tiers only write the
    run event.  Returns ``{"event": ..., "loop_card": ... | None}``.
    """
    event_payload = record_execution(event, path=run_events_path)
    loop_card = None
    if (
        event_payload.get("scoring_tier") in LOOP_CARD_SCORING_TIERS
        and event_payload.get("lever_ids")
    ):
        loop_card = append_loop_card(
            event_payload,
            loop_id=loop_id,
            hypothesis=hypothesis,
            changed_component=changed_component,
            situation_topology=situation_topology,
            path=ledger_path,
            **card_kwargs,
        )
    return {"event": event_payload, "loop_card": loop_card}


def evaluate_gate(before: float, after: float, *, min_delta: float = 0.0) -> str:
    return "promoted" if after - before > min_delta else "rejected"
