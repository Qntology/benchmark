#!/usr/bin/env python3
"""Rebuild contracts/nn_scenario_registry_v1.json from the three sibling repos.

The registry is a *snapshot* of the N:N scenario contracts owned by
premium-discount / louis-vision / logis-center.  It is not a benchmark score.
Run this after any of those contracts change, then run:

    python -m benchloop nn verify
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.nn_scenarios import (  # noqa: E402
    REGISTRY_PATH,
    WORKSPACE_ROOT,
    expand_not_claimed,
    scan_family,
)

# Facts that cannot be derived mechanically from the source contract.
FAMILIES = [
    {
        "id": "CNN",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/course_nn_guard_v1.json",
        "source_kind": "json_contract",
        "title": "코스 N:N 48 시나리오 — 첫 실행 가드 슬라이스 (CNN-36/43/44/48)",
    },
    {
        "id": "CL-SD",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/course_closed_loop_v1.json",
        "source_kind": "json_contract",
        "title": "실사용 체크포인트→합성 감사→세대별 증류→반출 봉인→자동 복권 폐루프 10",
    },
    {
        "id": "CL-OVF",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/course_overfit_isolation_v1.json",
        "source_kind": "json_contract",
        "title": "개인→조직 합성 증류 과적합 격리 8 (DOM-01..18 · CN4 0..11)",
    },
    {
        "id": "CN3",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/course_nav_team_v3.json",
        "source_kind": "json_contract",
        "title": "팀 합성 증류 v3 — CN3-TEAM-01..08 + CN3-81..88 (16)",
    },
    {
        "id": "AC",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/accessible_nav_v1.json",
        "source_kind": "json_contract",
        "title": "접근성 내비게이션 6 (AC-01..06; AC-04..06 소유는 raon-zena)",
    },
    {
        "id": "MC",
        "project": "premium-discount",
        "source": "../premium-discount/contracts/benchmark_mc_harness_v1.json",
        "source_kind": "json_contract",
        "title": "마인크래프트 하네스 12 (MC-01..12) — 사양 확정, 실행 not_claimed",
    },
    {
        "id": "LV-VNN",
        "project": "louis-vision",
        "source": "../louis-vision/contracts/vision_nn_distill_v1.json",
        "source_kind": "json_contract",
        "title": "louis-vision 6표면 비전 N:N 합성 증류 폐루프 18 (LV-VNN-01..18)",
    },
    {
        "id": "SD-NN",
        "project": "logis-center",
        "source": "../logis-center/SyntheticData/nn/scenarios.py",
        "source_kind": "python_scenarios",
        "title": "SD-NN 합성 데이터 12 시나리오 (다중 포맷 N:N + 현실 방해 요소)",
        "owner_test_files": [
            "../logis-center/apps/core/tests/it/nn_relay_scenarios.rs"
        ],
    },
]


def _git_head(repo: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(WORKSPACE_ROOT / repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception:  # noqa: BLE001
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def build() -> dict:
    families = []
    for meta in FAMILIES:
        family = dict(meta)
        source = (ROOT / family["source"]).resolve()
        if not source.is_file():
            raise SystemExit(f"missing N:N source: {source}")

        if family["source_kind"] == "python_scenarios":
            scanned = scan_family(family)
            family["case_ids"] = sorted(scanned["case_ids"])
            family["claimed_ids"] = list(family["case_ids"])
            family["not_claimed_ranges"] = []
            family["not_claimed_count"] = 0
            family["cases_claimed"] = len(scanned["case_ids"])
            family["cases_total"] = family["cases_claimed"]
            family["claim_status"] = "claimed"
            family["owner_tests"] = scanned["owner_tests"]
        else:
            data = json.loads(source.read_text(encoding="utf-8"))
            scanned = scan_family(family)
            family["case_ids"] = sorted(scanned["case_ids"])
            family["not_claimed_ranges"] = scanned["not_claimed"]
            expanded = expand_not_claimed(scanned["not_claimed"], family["id"])
            not_claimed_set = set(expanded)
            family["claimed_ids"] = sorted(
                case_id for case_id in scanned["case_ids"] if case_id not in not_claimed_set
            )
            family["not_claimed_count"] = len(expanded)
            family["cases_claimed"] = len(family["claimed_ids"])
            family["cases_total"] = family["cases_claimed"] + family["not_claimed_count"]
            if not scanned["not_claimed"]:
                family["claim_status"] = "claimed"
            elif family["cases_claimed"] == 0:
                family["claim_status"] = "not_claimed"
            else:
                family["claim_status"] = "partial"
            family["owner_tests"] = scanned["owner_tests"]

        families.append(family)

    return {
        "schema": "benchmark_nn_scenario_registry_v1",
        "reviewed_at": "2026-12-21",
        "note": (
            "정적 인벤토리다. 공식 벤치마크 점수가 아니다. "
            "원본 계약이 바뀌면 scripts/build_nn_scenario_registry.py로 재생성 후 "
            "python -m benchloop nn verify."
        ),
        "source_commits": {
            "premium-discount": _git_head("premium-discount"),
            "louis-vision": _git_head("louis-vision"),
            "logis-center": _git_head("logis-center"),
        },
        "families": families,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=REGISTRY_PATH)
    args = parser.parse_args()
    registry = build()
    args.out.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out} ({len(registry['families'])} families)")
    for family in registry["families"]:
        owners = family["owner_tests"]
        print(
            f"  {family['id']:<7} {family['project']:<16} "
            f"claimed={family['cases_claimed']}/{family['cases_total']:<3} "
            f"owners present={owners['present']} planned={owners['planned']} missing={len(owners['missing'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
