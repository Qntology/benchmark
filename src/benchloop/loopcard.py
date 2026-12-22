from __future__ import annotations

from typing import Any

REQUIRED_FIELDS = (
    "loop_id",
    "suite",
    "validation_track",
    "owner_layer",
    "situation_topology",
    "hypothesis",
    "lever_ids",
    "changed_component",
    "eval_slice",
    "primary_metric",
    "scoring_mode",
    "gate",
    "ledger_prev",
    "ledger_hash",
)
SUITES = {"mind2web2", "online-mind2web", "osworld-v2.1", "osworld-local", "minecraft"}
TRACKS = {"D", "R", "Loop_D", "Loop_R"}
LAYERS = {"OBS", "SCORE", "ACT", "DISTILL", "HARNESS"}
GATE_RESULTS = {"promoted", "rejected", "rolled_back", "pending"}
SCORING_TIERS = {
    "L0_PRECOND",
    "L1_SPEC_AUDIT",
    "L2_CATALOG_COVERAGE",
    "L3_REPLAY",
    "L4_INTERNAL_SCENARIO",
    "L5_CALIBRATED_JUDGE",
    "OFFICIAL_LOOP_R",
}


def validate_loop_card(card: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in card:
            errors.append(f"missing field: {field}")
    if card.get("suite") not in SUITES:
        errors.append(f"invalid suite: {card.get('suite')!r}")
    if card.get("validation_track") not in TRACKS:
        errors.append("validation_track must be D/R/Loop_D/Loop_R")
    if card.get("owner_layer") not in LAYERS:
        errors.append("owner_layer must be OBS/SCORE/ACT/DISTILL/HARNESS")
    levers = card.get("lever_ids")
    if not isinstance(levers, list) or len(levers) != 1:
        errors.append("lever_ids must contain exactly one lever")
    gate = card.get("gate")
    if not isinstance(gate, dict) or gate.get("result") not in GATE_RESULTS:
        errors.append("gate.result must be promoted/rejected/rolled_back/pending")
    suite = card.get("suite")
    scoring_mode = card.get("scoring_mode")
    if suite == "osworld-local" and scoring_mode != "internal_scenario":
        errors.append("osworld-local must use internal_scenario scoring")
    if suite in SUITES - {"osworld-local"} and scoring_mode != "native_official":
        errors.append("official suite must use native_official scoring")
    scoring_tier = card.get("scoring_tier")
    if scoring_tier is not None and scoring_tier not in SCORING_TIERS:
        errors.append(f"invalid scoring_tier: {scoring_tier!r}")
    debt_ids = card.get("debt_ids")
    if debt_ids is not None:
        if not isinstance(debt_ids, list) or len(debt_ids) > 5:
            errors.append("debt_ids must be a list of at most 5 items")
    calibration = card.get("judge_calibration")
    if calibration is not None:
        if not isinstance(calibration, dict):
            errors.append("judge_calibration must be an object")
        else:
            for key in ("tpr", "tnr"):
                value = calibration.get(key)
                if value is not None and not 0.0 <= float(value) <= 1.0:
                    errors.append(f"judge_calibration.{key} must be in [0,1]")
    return errors
