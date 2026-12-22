from __future__ import annotations

import re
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
CANONICAL_SCORING_TIERS = (
    "L0_PRECOND",
    "L1_SCHEMA_DET",
    "L2_REPLAY_FUNC",
    "L3_APP_HARNESS",
    "L4_CALIBRATED_SIM",
    "L5_CALIBRATED_JUDGE",
    "OFFICIAL_LOOP_R",
)
SCORING_TIERS = set(CANONICAL_SCORING_TIERS)
LEGACY_SCORING_TIER_ALIASES = {
    "L1_SPEC_AUDIT": "L1_SCHEMA_DET",
    "L2_CATALOG_COVERAGE": "L1_SCHEMA_DET",
    "L3_REPLAY": "L2_REPLAY_FUNC",
    "L4_INTERNAL_SCENARIO": "L3_APP_HARNESS",
}
ACCEPTED_SCORING_TIERS = SCORING_TIERS | set(LEGACY_SCORING_TIER_ALIASES)
LEVER_ID_RE = re.compile(r"^LE-(?:0[1-9]|1[0-3])$")


def normalize_scoring_tier(tier: Any) -> str | None:
    """Map legacy scoring-tier aliases to canonical names; None if unknown."""
    if not isinstance(tier, str):
        return None
    if tier in SCORING_TIERS:
        return tier
    return LEGACY_SCORING_TIER_ALIASES.get(tier)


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
    elif not isinstance(levers[0], str) or not LEVER_ID_RE.match(levers[0]):
        errors.append("lever_ids must be a lever id LE-01..LE-13")
    gate = card.get("gate")
    if not isinstance(gate, dict) or gate.get("result") not in GATE_RESULTS:
        errors.append("gate.result must be promoted/rejected/rolled_back/pending")
    suite = card.get("suite")
    scoring_mode = card.get("scoring_mode")
    if suite == "osworld-local" and scoring_mode != "internal_scenario":
        errors.append("osworld-local must use internal_scenario scoring")
    if suite in SUITES - {"osworld-local"} and scoring_mode != "native_official":
        errors.append("official suite must use native_official scoring")

    if "schema_version" in card and card["schema_version"] != "1.2":
        errors.append('schema_version must be "1.2"')
    if "generation" in card:
        generation = card["generation"]
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
            errors.append("generation must be an integer >= 0")

    scoring_tier = card.get("scoring_tier")
    if scoring_tier is not None:
        if not isinstance(scoring_tier, str) or scoring_tier not in ACCEPTED_SCORING_TIERS:
            errors.append(f"invalid scoring_tier: {scoring_tier!r}")
    normalized_tier = normalize_scoring_tier(scoring_tier)

    validation_track = card.get("validation_track")
    if validation_track in {"Loop_D", "D"} and normalized_tier == "OFFICIAL_LOOP_R":
        errors.append("Loop_D/D validation_track may not use OFFICIAL_LOOP_R scoring_tier")
    gate_result = gate.get("result") if isinstance(gate, dict) else None
    if gate_result == "promoted" and normalized_tier in {"L5_CALIBRATED_JUDGE", "OFFICIAL_LOOP_R"}:
        statistical_gate = card.get("statistical_gate")
        if not isinstance(statistical_gate, dict) or not statistical_gate.get("promoted"):
            errors.append(
                "promoted L5_CALIBRATED_JUDGE/OFFICIAL_LOOP_R card requires statistical_gate.promoted = true"
            )

    runtime_profile = card.get("runtime_profile")
    if runtime_profile is not None:
        if not isinstance(runtime_profile, dict):
            errors.append("runtime_profile must be an object")
        elif runtime_profile.get("storage_mount_mode") == "fuse_direct":
            errors.append(
                "runtime_profile.storage_mount_mode must not be fuse_direct (L0 requires local_nvme_staged)"
            )
    eval_hygiene = card.get("eval_hygiene")
    if eval_hygiene is not None:
        if not isinstance(eval_hygiene, dict):
            errors.append("eval_hygiene must be an object")
        else:
            reference_reads = eval_hygiene.get("reference_reads_count")
            if (
                reference_reads is not None
                and normalized_tier == "L4_CALIBRATED_SIM"
                and reference_reads != 0
            ):
                errors.append(
                    "L4_CALIBRATED_SIM requires eval_hygiene.reference_reads_count == 0"
                )
    distill_isolation = card.get("distill_isolation")
    if distill_isolation is not None:
        if not isinstance(distill_isolation, dict):
            errors.append("distill_isolation must be an object")
        else:
            from .distill_isolation import validate_distill_isolation

            errors.extend(validate_distill_isolation(distill_isolation))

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
                if value is not None:
                    try:
                        numeric = float(value)
                    except (TypeError, ValueError):
                        errors.append(f"judge_calibration.{key} must be in [0,1]")
                        continue
                    if not 0.0 <= numeric <= 1.0:
                        errors.append(f"judge_calibration.{key} must be in [0,1]")
    return errors
