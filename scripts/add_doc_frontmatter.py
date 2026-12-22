#!/usr/bin/env python3
"""Add normative frontmatter to key docs (idempotent)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DOCS = {
    "docs/SCORING_POLICY.md": {
        "doc_id": "scoring-policy",
        "title": "Scoring Policy — native official only",
        "doc_type": "policy",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L1_SPEC_AUDIT", "L5_CALIBRATED_JUDGE", "OFFICIAL_LOOP_R"],
        "contracts_bound": [
            "contracts/local_deterministic_scoring_v1.json",
            "contracts/loop_card.schema.json",
        ],
        "rust_crates_bound": [],
    },
    "docs/NO_VM_ARCHITECTURE.md": {
        "doc_id": "no-vm-architecture",
        "title": "No-VM architecture",
        "doc_type": "architecture",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L4_INTERNAL_SCENARIO", "OFFICIAL_LOOP_R"],
        "contracts_bound": ["contracts/project_routing_v1.json"],
        "rust_crates_bound": ["premium-discount", "logis-center", "louis-vision"],
    },
    "docs/TASK_CATALOGS.md": {
        "doc_id": "task-catalogs",
        "title": "Task catalogs",
        "doc_type": "reference",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L1_SPEC_AUDIT", "L2_CATALOG_COVERAGE"],
        "contracts_bound": [
            "suites/mind2web2/task_catalog.json",
            "suites/online-mind2web/task_catalog.json",
            "suites/osworld/task_catalog.json",
            "suites/minecraft/task_catalog.json",
        ],
        "rust_crates_bound": [],
    },
    "docs/LOCAL_DETERMINISTIC_SCORING.md": {
        "doc_id": "local-deterministic-scoring",
        "title": "L1_SPEC_AUDIT — local deterministic task scoring",
        "doc_type": "policy",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L1_SPEC_AUDIT"],
        "contracts_bound": ["contracts/local_deterministic_scoring_v1.json"],
        "rust_crates_bound": [],
    },
    "docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md": {
        "doc_id": "two-track-local-colab-2026-12-22",
        "title": "Local and Colab two-track reorganization",
        "doc_type": "architecture",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L4_INTERNAL_SCENARIO", "OFFICIAL_LOOP_R"],
        "contracts_bound": ["contracts/rust_pin_manifest_v1.json"],
        "rust_crates_bound": ["premium-discount", "logis-center", "louis-vision"],
    },
    "docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md": {
        "doc_id": "colab-pro-h100-official-benchmark-design-2026-12-22",
        "title": "Colab Pro H100 official benchmark design",
        "doc_type": "runbook",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L4_INTERNAL_SCENARIO", "OFFICIAL_LOOP_R"],
        "contracts_bound": ["contracts/official_scorer_v1.json"],
        "rust_crates_bound": [],
    },
    "docs/VALIDATION_RUNBOOK.md": {
        "doc_id": "validation-runbook",
        "title": "Benchmark validation runbook",
        "doc_type": "runbook",
        "status": "active",
        "authority": "normative",
        "scoring_tiers": ["L0_PRECOND", "L4_INTERNAL_SCENARIO", "OFFICIAL_LOOP_R"],
        "contracts_bound": ["contracts/task_result.schema.json"],
        "rust_crates_bound": ["premium-discount", "logis-center", "louis-vision"],
    },
    "docs/LEADERBOARD_TARGETS.md": {
        "doc_id": "leaderboard-targets",
        "title": "Leaderboard targets",
        "doc_type": "reference",
        "status": "active",
        "authority": "non_normative",
        "scoring_tiers": ["OFFICIAL_LOOP_R"],
        "contracts_bound": ["contracts/leaderboard_targets_v1.json"],
        "rust_crates_bound": [],
    },
}


def render(meta: dict) -> str:
    lines = ["---"]
    for key, value in meta.items():
        if isinstance(value, list):
            lines.append(f"{key}: [{', '.join(value)}]")
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    for relative, meta in DOCS.items():
        path = ROOT / relative
        text = path.read_text(encoding="utf-8")
        if text.startswith("---\n"):
            continue
        path.write_text(render(meta) + text, encoding="utf-8")
        print("frontmatter", relative)


if __name__ == "__main__":
    main()