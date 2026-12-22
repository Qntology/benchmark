"""BM-SD / CL-OVF scaffolding (checklist §3.4).

The contract captures the fixed constants and the six CL-OVF gates so a
future Colab campaign can validate its evidence without re-reading prose.
Nothing here runs a model or produces a score.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

CONTRACT_PATH = REPO_ROOT / "contracts" / "distill_isolation_v1.json"
# The contract says O_i^T A_t = 0; the numeric tolerance used by the
# loop-card validator is 0.1 (max absolute cosine) pending a tighter
# measurement on real adapters.
DEFAULT_ORTHOGONALITY_TOL = 0.1


def load_contract(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else CONTRACT_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def wire_sizes_ok(value: Any, contract: dict[str, Any] | None = None) -> bool:
    """Accept True, or a list whose sorted ints equal the five wire sizes."""
    if value is True:
        return True
    if isinstance(value, (list, tuple)):
        expected = (contract or load_contract())["wire_sizes_bytes"]
        try:
            return sorted(int(v) for v in value) == sorted(int(v) for v in expected)
        except (TypeError, ValueError):
            return False
    return False


def validate_distill_isolation(
    record: dict[str, Any], *, contract: dict[str, Any] | None = None
) -> list[str]:
    """Validate the loop-card ``distill_isolation`` evidence block."""
    contract = contract or load_contract()
    errors: list[str] = []
    if not isinstance(record, dict):
        return ["distill_isolation must be an object"]
    if "total_eligible_ess" not in record:
        errors.append("distill_isolation.total_eligible_ess is required")
    else:
        value = record["total_eligible_ess"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            errors.append("distill_isolation.total_eligible_ess must be a number >= 0")
    for key in ("knots_ties_cka_gain", "olora_orthogonality_max_cos"):
        if key in record and (
            isinstance(record[key], bool) or not isinstance(record[key], (int, float))
        ):
            errors.append(f"distill_isolation.{key} must be numeric")
    if "olora_orthogonality_max_cos" in record:
        try:
            if abs(float(record["olora_orthogonality_max_cos"])) > DEFAULT_ORTHOGONALITY_TOL:
                errors.append(
                    "distill_isolation.olora_orthogonality_max_cos exceeds tolerance"
                )
        except (TypeError, ValueError):
            errors.append("distill_isolation.olora_orthogonality_max_cos must be numeric")
    if "wire_sizes_verified" not in record:
        errors.append("distill_isolation.wire_sizes_verified is required")
    elif not wire_sizes_ok(record["wire_sizes_verified"], contract):
        errors.append(
            "distill_isolation.wire_sizes_verified must be true or the five wire sizes"
        )
    return errors


def validate_student_head(name: str, params: int, *, contract: dict[str, Any] | None = None) -> bool:
    contract = contract or load_contract()
    head = contract["student_heads"].get(name)
    return bool(head) and int(params) == int(head["params"])


def cl_ovf_stage_ids(contract: dict[str, Any] | None = None) -> list[str]:
    contract = contract or load_contract()
    return [stage["id"] for stage in contract["cl_ovf_stages"]]


def validate_cl_ovf_evidence(evidence: dict[str, Any]) -> list[str]:
    """All six CL-OVF stages must be present and marked passed."""
    errors: list[str] = []
    stages = evidence.get("cl_ovf_stages") if isinstance(evidence, dict) else None
    if not isinstance(stages, dict):
        return ["cl_ovf_stages must be an object keyed by stage id"]
    for stage_id in cl_ovf_stage_ids():
        entry = stages.get(stage_id)
        if not isinstance(entry, dict) or entry.get("passed") is not True:
            errors.append(f"CL-OVF stage missing or not passed: {stage_id}")
    return errors
