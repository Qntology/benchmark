"""Dataset review for the difficulty-calibrated local benchmark slices.

The 2026-12-22 difficulty calibration matched public references to the official
difficulty definitions.  This module is the *review* step that runs before a
local benchmark attempt:

- it re-checks the committed calibration inputs (counts, thresholds, hashes,
  distributions, replay arithmetic) without network access;
- it applies ``suites/online-mind2web/label_audit_v1.json``: 15 of the 173
  recovered reference-length labels had a material semantic difference from
  their public source task and are rejected for the reviewed local subset;
- it records the boundary of every suite (what can and cannot be used as a
  difficulty-preserving local slice).

Everything here is local calibration evidence, not an official leaderboard
score (``official_leaderboard: false``, ``official_score: null``).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .difficulty import (
    MIND2WEB2_COMPLEXITY_PATH,
    ONLINE_BASELINES_PATH,
    ONLINE_CATALOG_PATH,
    load_difficulty_profile,
    mind2web2_complexity_report,
    online_replay_report,
    osworld_difficulty_report,
    reference_length_difficulty,
    select_mind2web2_complexity_subset,
)
from .manifest import REPO_ROOT

REVIEWED_AT = "2026-12-22"
ONLINE_AUDIT_PATH = REPO_ROOT / "suites" / "online-mind2web" / "label_audit_v1.json"
MIND2WEB2_CATALOG_PATH = REPO_ROOT / "suites" / "mind2web2" / "task_catalog.json"
ONLINE_MATCHES_PATH = REPO_ROOT / "suites" / "online-mind2web" / "reference_length_matches_v1.json"
DATASET_REVIEW_LEDGER = REPO_ROOT / "ledger" / "dataset_reviews.jsonl"
# The public checkout is not on every machine; what needs it says so instead of failing.
MIND2WEB2_REPO = Path(os.environ.get("BENCHLOOP_MIND2WEB2_ROOT") or r"C:\Users\HP\bench\Mind2Web-2")


def _check(check_id: str, passed: bool | None, detail: str = "") -> dict[str, Any]:
    return {"id": check_id, "passed": passed, "detail": detail}


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _count_passed(checks: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "passed": sum(1 for row in checks if row["passed"] is True),
        "failed": sum(1 for row in checks if row["passed"] is False),
        "skipped": sum(1 for row in checks if row["passed"] is None),
        "total": len(checks),
    }


def _online_replay_for_task_ids(task_ids: set[str]) -> dict[str, Any]:
    """Recompute the official-distribution-weighted replay on a task subset."""
    catalog = _load(ONLINE_CATALOG_PATH)
    baselines = _load(ONLINE_BASELINES_PATH)
    distribution = load_difficulty_profile()["suites"]["online-mind2web"]["distribution"]
    labeled = [task for task in catalog["tasks"] if task["id"] in task_ids]
    by_tier = {
        tier: [task["id"] for task in labeled if task["difficulty"] == tier]
        for tier in ("easy", "medium", "hard")
    }
    rows = []
    for agent, spec in baselines["agents"].items():
        rates: dict[str, float] = {}
        for tier, ids in by_tier.items():
            successes = sum(1 for task_id in ids if baselines["outcomes"][task_id][agent])
            rates[tier] = round(100.0 * successes / len(ids), 4) if ids else 0.0
        weighted = round(
            sum(distribution[tier] * rates[tier] for tier in by_tier) / 300.0, 4
        )
        published = {tier: float(spec["published"][tier]) for tier in by_tier}
        published_weighted = round(
            sum(distribution[tier] * published[tier] for tier in by_tier) / 300.0, 4
        )
        rows.append(
            {
                "agent": agent,
                "tier_success_rate": rates,
                "difficulty_weighted_score": weighted,
                "published_difficulty_weighted_score": published_weighted,
                "calibration_delta_pp": round(weighted - published_weighted, 4),
            }
        )
    deltas = [abs(row["calibration_delta_pp"]) for row in rows]
    return {
        "task_count": len(labeled),
        "tier_counts": {tier: len(ids) for tier, ids in by_tier.items()},
        "official_tier_weights": distribution,
        "agents": rows,
        "mean_absolute_calibration_delta_pp": round(sum(deltas) / len(deltas), 4),
        "max_absolute_calibration_delta_pp": round(max(deltas), 4),
        "local_agent_score": None,
        "official_leaderboard": False,
        "official_score": None,
    }


def review_mind2web2() -> dict[str, Any]:
    """Review the rubric-complexity-matched public dev subset."""
    report = mind2web2_complexity_report()
    profile = load_difficulty_profile()["suites"]["mind2web2"]
    target = profile["rubric_complexity"]
    catalog = _load(MIND2WEB2_CATALOG_PATH)
    catalog_by_id = {row["id"]: row for row in catalog["tasks"]}
    probe = _load(MIND2WEB2_COMPLEXITY_PATH)
    probe_by_id = {row["id"]: row for row in probe["tasks"]}
    subset = report["selected_subset"]
    ids = subset["task_ids"]
    means = subset["mean_complexity"]
    relative_errors = {
        key: round(abs(means[key] - target[f"avg_{key}"]) / target[f"avg_{key}"], 4)
        for key in ("total_nodes", "leaf_nodes", "depth")
    }
    recomputed = select_mind2web2_complexity_subset(probe["tasks"], target)
    checks = [
        _check(
            "MW2-01",
            subset["task_count"] == 4 and len(set(ids)) == 4,
            f"selected subset = {ids}",
        ),
        _check(
            "MW2-02",
            all(task_id in catalog_by_id for task_id in ids),
            "every selected task id exists in the public dev task catalog",
        ),
        _check(
            "MW2-03",
            all(
                probe_by_id.get(task_id, {}).get("status") == "ok"
                and probe_by_id.get(task_id, {}).get("script_sha256_matches") is True
                for task_id in ids
            ),
            "all selected rubric probes are ok and their eval-script sha256 matches the catalog",
        ),
        _check(
            "MW2-04",
            all(error <= 0.10 for error in relative_errors.values()),
            f"relative errors vs official full-test averages: {relative_errors}",
        ),
        _check(
            "MW2-05",
            recomputed["task_ids"] == ids,
            "re-running the subset search returns the same 4 task ids",
        ),
        _check(
            "MW2-06",
            report["valid_probe_count"] == 9
            and report["script_errors"][0]["id"] == "buy_monitor",
            "9/10 public dev probes are structurally valid; buy_monitor probe error is recorded",
        ),
    ]

    # The eval scripts are in the separate public Mind2Web-2 checkout.  Review
    # their on-disk hashes when available; otherwise record the check as skipped.
    if MIND2WEB2_REPO.is_dir():
        on_disk = {
            task_id: (
                (MIND2WEB2_REPO / catalog_by_id[task_id]["script"]).is_file()
                and _sha256(MIND2WEB2_REPO / catalog_by_id[task_id]["script"])
                == catalog_by_id[task_id]["script_sha256"]
            )
            for task_id in ids
        }
        checks.append(
            _check(
                "MW2-07",
                all(on_disk.values()),
                f"on-disk eval-script sha256 matches for {ids}: {on_disk}",
            )
        )
    else:
        checks.append(
            _check(
                "MW2-07",
                None,
                "public Mind2Web-2 checkout is not available; committed probe hashes were checked",
            )
        )

    now = datetime.now(timezone.utc)
    notes = [
        "Public dev only: 4 of 10 dev tasks; the 120-task private test is gated.",
        "The subset matches rubric node/leaf/depth averages, not human time or website breadth.",
        (
            "ad_patent.py sets LAST_YEAR = datetime.utcnow().year - 1; on "
            f"{now.date().isoformat()} this is {now.year - 1}."
        ),
        "nyc_sport_event.py sets its event window to now..now+60 days at evaluation time.",
        "The rubric complexity probe uses a synthetic complete extraction; it is a structural proxy.",
    ]
    return {
        "suite": "mind2web2",
        "reviewed_at": REVIEWED_AT,
        "selected_task_ids": ids,
        "selected_task_count": len(ids),
        "complexity": {
            "official_full_mean": {
                "total_nodes": target["avg_total_nodes"],
                "leaf_nodes": target["avg_leaf_nodes"],
                "depth": target["avg_depth"],
            },
            "selected_mean": means,
            "relative_error": relative_errors,
        },
        "local_task_count": len(ids),
        "notes": notes,
        "checks": checks,
        "check_summary": _count_passed(checks),
        "verdict": "rubric_complexity_matched_local_subset_available",
        "official_leaderboard": False,
        "official_score": None,
    }


def review_online_mind2web() -> dict[str, Any]:
    """Review recovered reference-length labels and apply the manual audit."""
    catalog = _load(ONLINE_CATALOG_PATH)
    tasks = catalog["tasks"]
    matches = {row["task_id"]: row for row in _load(ONLINE_MATCHES_PATH)["matches"]}
    baselines = _load(ONLINE_BASELINES_PATH)
    replay = online_replay_report()
    audit = _load(ONLINE_AUDIT_PATH)
    rejected_ids = {row["task_id"] for row in audit["rejected"]}
    labeled = [task for task in tasks if task["difficulty"]]
    labeled_ids = {task["id"] for task in labeled}
    accepted_ids = labeled_ids - rejected_ids

    label_rule_ok = all(
        task["difficulty"] == reference_length_difficulty(int(task["reference_length"]))
        for task in labeled
    )
    unlabeled_rule_ok = all(
        task["difficulty"] is None
        and task["reference_length"] is None
        and bool(task.get("unavailable_reason"))
        for task in tasks
        if not task["difficulty"]
    )
    threshold_ok = all(
        float(task["reference_source"]["match_score"]) >= 0.80 for task in labeled
    )
    updated_ok = all(not matches[task["id"]]["updated_task"] for task in labeled)
    annotations = [task["reference_source"]["annotation_id"] for task in labeled]
    outcomes_complete = all(
        isinstance(baselines["outcomes"].get(task_id, {}).get(agent), bool)
        for task_id in labeled_ids
        for agent in baselines["agents"]
    )

    checks = [
        _check(
            "OMW-01",
            len(tasks) == 300
            and len({task["id"] for task in tasks}) == 300
            and len({task["instruction"] for task in tasks}) == 300,
            "300 tasks, 300 unique ids, 300 unique instructions",
        ),
        _check(
            "OMW-02",
            len(labeled) == 173
            and catalog["labeled_count"] == 173
            and catalog["unlabeled_count"] == 127,
            "labeled 173 / unlabeled 127",
        ),
        _check(
            "OMW-03",
            label_rule_ok and unlabeled_rule_ok,
            "difficulty == reference_length rule (<=5 / 6-10 / >=11); unlabeled tasks keep null and a reason",
        ),
        _check(
            "OMW-04",
            threshold_ok and updated_ok,
            "all 173 labels have match_score >= 0.80 and are not live-updated replacements",
        ),
        _check(
            "OMW-05",
            len(set(annotations)) == len(annotations),
            "173 labeled tasks use 173 distinct public Mind2Web source annotations",
        ),
        _check(
            "OMW-06",
            outcomes_complete,
            "all 6 public baseline outcomes exist for every labeled task",
        ),
        _check(
            "OMW-07",
            replay["tier_counts"] == {"easy": 70, "medium": 83, "hard": 20}
            and replay["official_tier_weights"] == {"easy": 83, "medium": 143, "hard": 74}
            and replay["mean_absolute_calibration_delta_pp"] < 3.0
            and replay["max_absolute_calibration_delta_pp"] < 5.0,
            (
                "public baseline replay on the unreviewed 173-label set: "
                f"mean abs delta {replay['mean_absolute_calibration_delta_pp']}pp, "
                f"max {replay['max_absolute_calibration_delta_pp']}pp"
            ),
        ),
        _check(
            "OMW-08",
            len(audit["rejected"]) == 15
            and rejected_ids <= labeled_ids
            and audit["counts"]["accepted"] == 158,
            "manual semantic audit rejects 15 of 173 labels; reviewed subset = 158",
        ),
    ]

    reviewed_replay = _online_replay_for_task_ids(accepted_ids)
    checks.append(
        _check(
            "OMW-09",
            reviewed_replay["task_count"] == 158
            and reviewed_replay["tier_counts"] == {"easy": 66, "medium": 80, "hard": 12},
            (
                "reviewed 158-label replay recomputed; "
                f"mean abs delta {reviewed_replay['mean_absolute_calibration_delta_pp']}pp, "
                f"max {reviewed_replay['max_absolute_calibration_delta_pp']}pp"
            ),
        )
    )

    return {
        "suite": "online-mind2web",
        "reviewed_at": REVIEWED_AT,
        "task_count": 300,
        "labeled_count": 173,
        "unlabeled_count": 127,
        "unlabeled_reasons": {
            "no_public_reference_match_at_threshold": sum(
                1
                for task in tasks
                if task.get("unavailable_reason") == "no_public_reference_match_at_threshold"
            ),
            "live_task_update_changed_reference": sum(
                1
                for task in tasks
                if task.get("unavailable_reason") == "live_task_update_changed_reference"
            ),
        },
        "unreviewed_catalog_replay": replay,
        "manual_audit": {
            "schema": audit["schema"],
            "rejected_count": len(audit["rejected"]),
            "accepted_count": len(accepted_ids),
            "accepted_distribution": reviewed_replay["tier_counts"],
            "rejected": audit["rejected"],
        },
        "local_task_count": len(accepted_ids),
        "reviewed_replay": reviewed_replay,
        "notes": [
            "The 173 labels are recovered from public Mind2Web action sequences, not from the gated Online-Mind2Web reference_length column.",
            "15 labels changed a constraint, entity, quantity, time window or ranking criterion and were rejected for the reviewed local subset.",
            "The 127 unlabeled tasks are unknown, not zero and not easy.",
            "Reviewed replay calibration error is 3.52pp mean / 6.01pp max (unreviewed 2.59pp / 4.26pp).",
        ],
        "checks": checks,
        "check_summary": _count_passed(checks),
        "verdict": "reviewed_reference_length_replay_subset_available",
        "official_leaderboard": False,
        "official_score": None,
    }


def review_osworld() -> dict[str, Any]:
    """Review the aggregate-only OSWorld difficulty evidence."""
    report = osworld_difficulty_report()
    checks = [
        _check(
            "OSW-01",
            report["human_difficulty_total"] == 108
            and report["human_difficulty_distribution"] == {"easy": 9, "medium": 61, "hard": 38},
            "official human-difficulty distribution sums to 108",
        ),
        _check(
            "OSW-02",
            report["time_bin_total"] == 108 and len(report["time_bins"]) == 5,
            "five time bins sum to 108",
        ),
        _check(
            "OSW-03",
            report["human_labeled_task_count"] == 0,
            "no per-task human difficulty labels are public; none were invented",
        ),
        _check(
            "OSW-04",
            report["agent_showcase_task_count"] == 9
            and all(row["run_count"] == 6 for row in report["agent_showcase"])
            and all(
                row["agent_difficulty"]
                == ("easy" if row["mean_score"] > 0.7 else "hard" if row["mean_score"] < 0.3 else "medium")
                for row in report["agent_showcase"]
            ),
            "9 showcase tasks x 6 model runs; agent difficulty recomputes from mean_score",
        ),
        _check(
            "OSW-05",
            report["step_budget"] == 500 and report["avg_scoring_checkpoints"] == 27.25,
            "500-step budget and 27.25 average scoring checkpoints recorded",
        ),
    ]
    return {
        "suite": "osworld-v2.1",
        "reviewed_at": REVIEWED_AT,
        "human_difficulty_distribution": report["human_difficulty_distribution"],
        "time_bin_total": report["time_bin_total"],
        "human_labeled_task_count": report["human_labeled_task_count"],
        "agent_showcase_task_count": report["agent_showcase_task_count"],
        "local_task_count": 0,
        "notes": [
            "Only the official aggregate human-time profile and the 9 public showcase tasks are available.",
            "There is no task-level difficulty-preserving OSWorld slice on this host (gated task classes + no VM).",
            "OSWorld-local internal scenarios are unofficial and cannot substitute for the 108 official tasks.",
        ],
        "checks": checks,
        "check_summary": _count_passed(checks),
        "verdict": "aggregate_profile_only_no_local_task_slice",
        "official_leaderboard": False,
        "official_score": None,
    }


def review_minecraft() -> dict[str, Any]:
    """Review the Minecraft contract boundary (internal contract, not a CUA-bench task slice)."""
    profile = load_difficulty_profile()["suites"]["minecraft"]
    checks = [
        _check(
            "MC-01",
            profile["milestone_steps"] == 13,
            "reference ladder has 13 milestones",
        ),
        _check(
            "MC-02",
            profile.get("official_leaderboard") is False,
            "there is no single official Minecraft leaderboard; the Vals AI CUA-bench Game TASK: MINECRAFT tab is the reference view",
        ),
        _check(
            "MC-03",
            profile["leader_reference"]["name"] == "Claude Opus 5.5"
            and profile["leader_reference"]["score_pct"] == 30.0,
            "reference leader snapshot is Claude Opus 5.5 30.00% (CUA-bench Game TASK: MINECRAFT; 3-way tie, 2026-12-22 corrected)",
        ),
    ]
    return {
        "suite": "minecraft",
        "reviewed_at": REVIEWED_AT,
        "milestone_steps": profile["milestone_steps"],
        "local_task_count": 0,
        "notes": [
            "MC-01..12 are internal contracts, not the CUA-bench Game task set.",
            "The louis-vision sandbox-game minecraft_like sim baseline is a LOCAL simulator result (official:false), not an official CUA-bench score.",
            "No official difficulty or score claim can be made from the internal contracts.",
        ],
        "checks": checks,
        "check_summary": _count_passed(checks),
        "verdict": "local_sim_baseline_no_official_task_slice",
        "official_leaderboard": False,
        "official_score": None,
    }


def dataset_review_report(suite: str | None = None) -> dict[str, Any]:
    builders = {
        "mind2web2": review_mind2web2,
        "online-mind2web": review_online_mind2web,
        "osworld-v2.1": review_osworld,
        "minecraft": review_minecraft,
    }
    if suite is not None:
        if suite not in builders:
            raise KeyError(f"unknown dataset-review suite: {suite}")
        selected = {suite: builders[suite]()}
    else:
        selected = {name: builder() for name, builder in builders.items()}
    summary = {
        name: {
            "verdict": row["verdict"],
            "local_task_count": row["local_task_count"],
            "checks": row["check_summary"],
        }
        for name, row in selected.items()
    }
    return {
        "schema": "benchmark_dataset_review_v1",
        "reviewed_at": REVIEWED_AT,
        "suites": selected,
        "summary": summary,
        "official_leaderboard": False,
        "official_score": None,
    }


def run_dataset_review() -> dict[str, Any]:
    report = dataset_review_report()
    now = datetime.now(timezone.utc)
    record = {
        "run_id": "datasetreview-" + now.strftime("%Y%m%dT%H%M%S"),
        "created_at": now.isoformat(),
        **report,
    }
    DATASET_REVIEW_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with DATASET_REVIEW_LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def read_dataset_reviews() -> list[dict[str, Any]]:
    if not DATASET_REVIEW_LEDGER.exists():
        return []
    return [
        json.loads(line)
        for line in DATASET_REVIEW_LEDGER.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
