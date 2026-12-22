from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .loop_record import (
    LOOP_CARD_SCORING_TIERS,
    append_loop_card,
    loop_cards_path_for,
    record_execution,
    result_to_execution_event,
    run_events_path_for,
)
from .manifest import REPO_ROOT

RESULTS_PATH = REPO_ROOT / "ledger" / "task_results.jsonl"

_LOOP_CARD_OPTIONAL_FIELDS = (
    "validation_track",
    "generation",
    "runtime_profile",
    "effective_crate_pins",
    "freeze_id",
    "eval_hygiene",
    "metrics",
    "distill_isolation",
    "artifact_bundle_sha256",
    "prev_card_sha256",
    "card_sha256",
    "first_blocking_critical_node",
    "eval_reference_date",
    "judge_calibration",
    "statistical_gate",
    "rust_pin_manifest",
    "reproducibility_locks",
    "postmortem_id",
    "debt_ids",
    "upstream_patches",
)


def append_result(
    result: dict[str, Any],
    path: Path | str | None = None,
    *,
    run_events_path: Path | str | None = None,
    ledger_path: Path | str | None = None,
) -> dict[str, Any]:
    """Append a legacy per-task result row and route it through run_events.

    The standalone JSONL destination and return value are unchanged.  Rows
    carrying suite/task_id/status also become validated ``run_events.jsonl``
    entries (using a sibling path for explicit temp destinations).  High-tier
    levered rows with loop-card metadata additionally append a hash-chained
    v1.2 loop card.
    """
    destination = Path(path) if path is not None else RESULTS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")

    event = result_to_execution_event(result)
    if event is None:
        return result
    payload = record_execution(
        event,
        path=run_events_path_for(destination, run_events_path=run_events_path),
    )

    if (
        payload.get("scoring_tier") in LOOP_CARD_SCORING_TIERS
        and isinstance(payload.get("lever_ids"), list)
        and len(payload["lever_ids"]) == 1
        and all(
            isinstance(result.get(key), str) and result.get(key)
            for key in ("loop_id", "hypothesis", "changed_component", "situation_topology")
        )
    ):
        gate = result.get("gate")
        gate_result = result.get("gate_result")
        if gate_result is None and isinstance(gate, dict):
            gate_result = gate.get("result")
        if not isinstance(gate_result, str):
            gate_result = "pending"
        card_kwargs: dict[str, Any] = {"gate_result": gate_result}
        for key in _LOOP_CARD_OPTIONAL_FIELDS:
            if result.get(key) is not None:
                card_kwargs[key] = result[key]
        append_loop_card(
            payload,
            loop_id=result["loop_id"],
            hypothesis=result["hypothesis"],
            changed_component=result["changed_component"],
            situation_topology=result["situation_topology"],
            path=loop_cards_path_for(destination, ledger_path=ledger_path),
            **card_kwargs,
        )
    return result


def read_results(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else RESULTS_PATH
    if not source.exists():
        return []
    return [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
