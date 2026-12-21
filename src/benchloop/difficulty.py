"""Difficulty-calibrated local benchmark profiles and offline replay.

The official suites do not expose one uniform difficulty field:

- Mind2Web 2: rubric complexity + human effort (no public easy/medium/hard label),
- Online-Mind2Web: human reference length (easy <=5, medium 6-10, hard >=11),
- OSWorld 2.1: human expected minutes + five time bins,
- Minecraft: external 13-step milestone ladder, not our internal MC contracts.

This module keeps those definitions separate and builds a local calibration view:

* Online-Mind2Web reference lengths are recovered from public Mind2Web action
  sequences. Per-tier replay rates are weighted by the official 83/143/74 task
  distribution, so the local subset has the official difficulty mix.
* Mind2Web 2 public dev rubrics are structurally probed and a subset is selected
  to match the full benchmark's average node/leaf/depth complexity.
* OSWorld uses the public aggregate human-time profile plus the nine public
  showcase trajectories; it does not invent 108 per-task human-time labels.

Every output is local calibration evidence, never an official leaderboard score.
"""

from __future__ import annotations

import itertools
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

DIFFICULTY_PROFILE_PATH = REPO_ROOT / "contracts" / "difficulty_profile_v1.json"
ONLINE_CATALOG_PATH = REPO_ROOT / "suites" / "online-mind2web" / "difficulty_catalog.json"
ONLINE_BASELINES_PATH = REPO_ROOT / "suites" / "online-mind2web" / "baseline_outcomes.json"
MIND2WEB2_COMPLEXITY_PATH = REPO_ROOT / "suites" / "mind2web2" / "rubric_complexity.json"
OSWORLD_EVIDENCE_PATH = REPO_ROOT / "suites" / "osworld" / "difficulty_evidence.json"
DIFFICULTY_LEDGER = REPO_ROOT / "ledger" / "difficulty_calibration.jsonl"

TIER_ORDER = ["easy", "medium", "hard"]


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_difficulty_profile() -> dict[str, Any]:
    return _load(DIFFICULTY_PROFILE_PATH)


def reference_length_difficulty(reference_length: int) -> str:
    """Online-Mind2Web official rule: easy <=5, medium 6-10, hard >=11."""
    if reference_length < 1:
        raise ValueError("reference_length must be positive")
    if reference_length <= 5:
        return "easy"
    if reference_length <= 10:
        return "medium"
    return "hard"


def human_time_difficulty(minutes: float) -> str:
    """OSWorld 2.0 human-time proxy: easy <30m, medium 30m-2h, hard >2h."""
    if minutes < 0:
        raise ValueError("minutes must be non-negative")
    if minutes < 30:
        return "easy"
    if minutes <= 120:
        return "medium"
    return "hard"


def agent_partial_difficulty(score: float) -> str:
    """OSWorld paper's illustrative empirical-agent difficulty thresholds."""
    if not 0.0 <= score <= 1.0:
        raise ValueError("score must be in [0, 1]")
    if score > 0.7:
        return "easy"
    if score < 0.3:
        return "hard"
    return "medium"


def online_difficulty_catalog() -> dict[str, Any]:
    return _load(ONLINE_CATALOG_PATH)


def online_difficulty_summary() -> dict[str, Any]:
    catalog = online_difficulty_catalog()
    counts = {tier: 0 for tier in TIER_ORDER}
    for task in catalog["tasks"]:
        if task.get("difficulty") in counts:
            counts[task["difficulty"]] += 1
    return {
        "suite": "online-mind2web",
        "task_count": catalog["task_count"],
        "labeled_count": catalog["labeled_count"],
        "unlabeled_count": catalog["unlabeled_count"],
        "labeled_distribution": counts,
        "official_distribution": load_difficulty_profile()["suites"]["online-mind2web"]["distribution"],
        "official_score": None,
    }


def online_replay_report() -> dict[str, Any]:
    """Replay public human baseline outcomes on the recovered difficulty subset.

    Tier rates come from the local subset; the aggregate uses official tier
    weights. The published rates are included only to measure calibration error.
    """
    catalog = online_difficulty_catalog()
    baselines = _load(ONLINE_BASELINES_PATH)
    distribution = load_difficulty_profile()["suites"]["online-mind2web"]["distribution"]
    labeled = [task for task in catalog["tasks"] if task.get("difficulty")]
    by_tier = {
        tier: [task["id"] for task in labeled if task["difficulty"] == tier]
        for tier in TIER_ORDER
    }
    rows = []
    for agent, spec in baselines["agents"].items():
        tier_rates: dict[str, float] = {}
        tier_counts: dict[str, int] = {}
        for tier in TIER_ORDER:
            task_ids = by_tier[tier]
            successes = sum(
                1 for task_id in task_ids if baselines["outcomes"][task_id][agent]
            )
            tier_counts[tier] = len(task_ids)
            tier_rates[tier] = round(100.0 * successes / len(task_ids), 4) if task_ids else 0.0
        weighted = sum(distribution[tier] * tier_rates[tier] for tier in TIER_ORDER) / sum(
            distribution.values()
        )
        published = {tier: float(spec["published"][tier]) for tier in TIER_ORDER}
        published_weighted = sum(
            distribution[tier] * published[tier] for tier in TIER_ORDER
        ) / sum(distribution.values())
        rows.append(
            {
                "agent": agent,
                "tier_counts": tier_counts,
                "tier_success_rate": tier_rates,
                "difficulty_weighted_score": round(weighted, 4),
                "published_tier_success_rate": published,
                "published_difficulty_weighted_score": round(published_weighted, 4),
                "calibration_delta_pp": round(weighted - published_weighted, 4),
            }
        )
    deltas = [abs(row["calibration_delta_pp"]) for row in rows]
    return {
        "suite": "online-mind2web",
        "method": "public_human_outcome_replay_on_recovered_reference_length_subset",
        "labeled_task_count": len(labeled),
        "tier_counts": {tier: len(by_tier[tier]) for tier in TIER_ORDER},
        "official_tier_weights": distribution,
        "agents": rows,
        "mean_absolute_calibration_delta_pp": round(sum(deltas) / len(deltas), 4),
        "max_absolute_calibration_delta_pp": round(max(deltas), 4),
        "local_agent_score": None,
        "official_leaderboard": False,
        "official_score": None,
    }


def _complexity_loss(
    rows: list[dict[str, Any]], target: dict[str, int]
) -> tuple[float, dict[str, float]]:
    means = {
        "total_nodes": sum(row["total_nodes"] for row in rows) / len(rows),
        "leaf_nodes": sum(row["leaf_nodes"] for row in rows) / len(rows),
        "depth": sum(row["depth"] for row in rows) / len(rows),
    }
    loss = sum(
        abs(means[key] - target[f"avg_{key}"]) / target[f"avg_{key}"]
        for key in ("total_nodes", "leaf_nodes", "depth")
    )
    return loss, means


def select_mind2web2_complexity_subset(
    tasks: list[dict[str, Any]], target: dict[str, int], min_size: int = 3
) -> dict[str, Any]:
    valid = [
        row
        for row in tasks
        if row.get("status") == "ok" and row.get("script_sha256_matches")
    ]
    best: tuple[float, int, tuple[str, ...], dict[str, float], list[dict[str, Any]]] | None = None
    for size in range(min_size, len(valid) + 1):
        for combo in itertools.combinations(valid, size):
            loss, means = _complexity_loss(list(combo), target)
            ids = tuple(row["id"] for row in combo)
            candidate = (loss, -size, ids, means, list(combo))
            if best is None or candidate[:3] < best[:3]:
                best = candidate
    if best is None:
        raise ValueError("no valid Mind2Web 2 rubric probes")
    loss, _, ids, means, rows = best
    return {
        "task_ids": list(ids),
        "task_count": len(ids),
        "mean_complexity": {key: round(value, 4) for key, value in means.items()},
        "relative_loss": round(loss, 6),
        "tasks": rows,
    }


def mind2web2_complexity_report() -> dict[str, Any]:
    profile = load_difficulty_profile()["suites"]["mind2web2"]
    target = profile["rubric_complexity"]
    probe = _load(MIND2WEB2_COMPLEXITY_PATH)
    subset = select_mind2web2_complexity_subset(probe["tasks"], target)
    valid = [row for row in probe["tasks"] if row.get("status") == "ok"]
    _, dev_means = _complexity_loss(valid, target)
    errors = [
        {"id": row["id"], "error": row.get("error", "unknown")}
        for row in probe["tasks"]
        if row.get("status") != "ok"
    ]
    within_10pct = all(
        abs(subset["mean_complexity"][key] - target[f"avg_{key}"]) / target[f"avg_{key}"]
        <= 0.10
        for key in ("total_nodes", "leaf_nodes", "depth")
    )
    return {
        "suite": "mind2web2",
        "method": "public_dev_structural_rubric_subset_matched_to_full_130_task_averages",
        "probe_task_count": probe["task_count"],
        "valid_probe_count": len(valid),
        "script_errors": errors,
        "all_valid_dev_mean_complexity": {
            key: round(value, 4) for key, value in dev_means.items()
        },
        "official_full_mean_complexity": {
            key: target[f"avg_{key}"] for key in ("total_nodes", "leaf_nodes", "depth")
        },
        "selected_subset": {
            key: value for key, value in subset.items() if key != "tasks"
        },
        "complexity_matched_within_10pct": within_10pct,
        "local_agent_score": None,
        "official_leaderboard": False,
        "official_score": None,
    }


def osworld_difficulty_report() -> dict[str, Any]:
    profile = load_difficulty_profile()["suites"]["osworld-v2.1"]
    evidence = _load(OSWORLD_EVIDENCE_PATH)
    distribution = profile["human_difficulty_distribution"]
    time_bins = profile["time_bins"]
    showcase = []
    for task in evidence["agent_showcase"]["tasks"]:
        recomputed = agent_partial_difficulty(float(task["mean_score"]))
        showcase.append(
            {
                "id": task["id"],
                "run_count": task["run_count"],
                "mean_steps": task["mean_steps"],
                "mean_score": task["mean_score"],
                "agent_difficulty": recomputed,
            }
        )
    return {
        "suite": "osworld-v2.1",
        "human_difficulty_distribution": distribution,
        "human_difficulty_total": sum(distribution.values()),
        "time_bin_total": sum(row["tasks"] for row in time_bins),
        "time_bins": time_bins,
        "human_labeled_task_count": evidence["human_labeled_task_count"],
        "agent_showcase_task_count": len(showcase),
        "agent_showcase": showcase,
        "step_budget": profile["step_budget"],
        "avg_scoring_checkpoints": profile["avg_scoring_checkpoints"],
        "local_agent_score": None,
        "official_leaderboard": False,
        "official_score": None,
    }


def minecraft_difficulty_report() -> dict[str, Any]:
    profile = load_difficulty_profile()["suites"]["minecraft"]
    return {
        "suite": "minecraft",
        "milestone_steps": profile["milestone_steps"],
        "official_leaderboard": False,
        "internal_contract_status": "design_only_not_claimed",
        "local_agent_score": None,
        "official_score": None,
    }


def difficulty_report(suite: str | None = None) -> dict[str, Any]:
    builders = {
        "mind2web2": mind2web2_complexity_report,
        "online-mind2web": online_replay_report,
        "osworld-v2.1": osworld_difficulty_report,
        "minecraft": minecraft_difficulty_report,
    }
    if suite is not None:
        if suite not in builders:
            raise KeyError(f"unknown difficulty suite: {suite}")
        selected = {suite: builders[suite]()}
    else:
        selected = {name: builder() for name, builder in builders.items()}
    return {
        "profile_schema": "benchmark_difficulty_profile_v1",
        "reviewed_at": load_difficulty_profile()["reviewed_at"],
        "suites": selected,
        "official_leaderboard": False,
        "official_score": None,
    }


def run_difficulty_calibration() -> dict[str, Any]:
    report = difficulty_report()
    now = datetime.now(timezone.utc)
    record = {
        "run_id": "difficulty-" + now.strftime("%Y%m%dT%H%M%S"),
        "created_at": now.isoformat(),
        **report,
    }
    DIFFICULTY_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with DIFFICULTY_LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def read_difficulty_calibrations() -> list[dict[str, Any]]:
    if not DIFFICULTY_LEDGER.exists():
        return []
    return [
        json.loads(line)
        for line in DIFFICULTY_LEDGER.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]