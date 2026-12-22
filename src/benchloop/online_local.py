"""Online-Mind2Web local reference-trajectory replay (NOT an official score).

The official Online-Mind2Web v2 track needs live websites, agent trajectories
and the WebJudge LLM.  This module runs the *public* reference action
sequences recovered from ``osunlp/Mind2Web`` through a deterministic local web
state model, so the reviewed local subset has an executable trajectory track:

- task text and tier come from ``difficulty_catalog.json`` / ``label_audit_v1``;
- actions come from the pinned public Mind2Web ``test.zip`` (not invented);
- every action is parsed, executed and recorded as a local trajectory;
- results are ``official:false`` / ``scoring_mode:internal_scenario``.

It does not visit live websites, does not call WebJudge, and does not produce an
official leaderboard score.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT
from .results import append_result

SUITE_DIR = REPO_ROOT / "suites" / "online-mind2web"
TRAJECTORY_PATH = SUITE_DIR / "reference_trajectories.json"
SCENARIO_PATH = SUITE_DIR / "local_scenarios.json"
BASELINE_PATH = SUITE_DIR / "baseline_outcomes.json"
LOCAL_RUN_LOG = REPO_ROOT / "ledger" / "online_mind2web_local_runs.jsonl"
DIFFICULTY_PROFILE = REPO_ROOT / "contracts" / "difficulty_profile_v1.json"

ACTION_RE = re.compile(r"^\[([^\]]*)\]\s*(.*?)\s*->\s*([A-Z]+)(?::\s*(.*))?$")
KNOWN_OPS = {"CLICK", "TYPE", "SELECT", "HOVER", "ENTER"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def post_stratified_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Post-stratify a reviewed local result list by the official difficulty mix.

    Weights are w_h = (N_h / 300) / (n_h / 158) for easy/medium/hard.  The
    weighted mean is a calibration diagnostic only (never an official score);
    Kish ESS is reported alongside because the weights are unequal.
    """
    from .stats_gate import calibration_weights, kish_ess, weighted_rate

    profile = json.loads(DIFFICULTY_PROFILE.read_text(encoding="utf-8"))
    official = profile["suites"]["online-mind2web"]["distribution"]
    local_counts = Counter(
        str(row.get("difficulty")) for row in results if row.get("difficulty")
    )
    if not local_counts:
        return {
            "post_stratified_score": None,
            "kish_ess": None,
            "post_stratification_weights": {},
        }
    weights = calibration_weights(dict(local_counts), official)
    scores = [float(row.get("score") or 0.0) for row in results]
    row_weights = [weights.get(str(row.get("difficulty")), 0.0) for row in results]
    return {
        "post_stratified_score": round(weighted_rate(scores, row_weights), 4),
        "kish_ess": round(kish_ess(row_weights), 2),
        "post_stratification_weights": weights,
    }


def load_reference_trajectories(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else TRAJECTORY_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def load_local_scenarios(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else SCENARIO_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def parse_action(action_repr: str) -> dict[str, Any]:
    """Parse ``[tag] target -> OP[: value]`` into an executable action."""
    match = ACTION_RE.match(action_repr)
    if not match:
        raise ValueError(f"unparseable action: {action_repr!r}")
    tag, target, op, value = match.groups()
    if op not in KNOWN_OPS:
        raise ValueError(f"unsupported action op {op!r}: {action_repr!r}")
    return {
        "tag": tag,
        "target": target.strip(),
        "op": op,
        "value": value,
    }


class LocalWebReplay:
    """Deterministic local web state model for reference-trajectory replay."""

    def __init__(self, website: str | None) -> None:
        self.state: dict[str, Any] = {
            "website": website,
            "url": f"https://{website}.local/" if website else "about:blank",
            "history": [],
            "fields": {},
            "selections": {},
            "clicks": [],
            "hovered": None,
            "entered": False,
            "last_target": None,
            "mutations": 0,
        }
        self.steps: list[dict[str, Any]] = []

    def execute(self, action_repr: str) -> dict[str, Any]:
        action = parse_action(action_repr)
        tag, target, op, value = (
            action["tag"],
            action["target"],
            action["op"],
            action["value"],
        )
        effective_target = target or self.state["last_target"] or f"<{tag}>"
        if op == "CLICK":
            self.state["clicks"].append(effective_target)
            self.state["last_target"] = effective_target
            self.state["mutations"] += 1
        elif op == "TYPE":
            if value is None:
                raise ValueError(f"TYPE without value: {action_repr!r}")
            self.state["fields"][effective_target] = value
            self.state["last_target"] = effective_target
            self.state["mutations"] += 1
        elif op == "SELECT":
            if value is None:
                raise ValueError(f"SELECT without value: {action_repr!r}")
            self.state["selections"][effective_target] = value
            self.state["last_target"] = effective_target
            self.state["mutations"] += 1
        elif op == "HOVER":
            self.state["hovered"] = effective_target
            self.state["last_target"] = effective_target
        elif op == "ENTER":
            self.state["entered"] = True
            self.state["mutations"] += 1
        step = {
            "index": len(self.steps) + 1,
            "action_repr": action_repr,
            "tag": tag,
            "target": target,
            "effective_target": effective_target,
            "op": op,
            "value": value,
            "ok": True,
            "observation": {
                "url": self.state["url"],
                "clicks": len(self.state["clicks"]),
                "fields": len(self.state["fields"]),
                "selections": len(self.state["selections"]),
                "mutations": self.state["mutations"],
            },
        }
        self.steps.append(step)
        self.state["history"].append(action_repr)
        return step


def replay_trajectory(trajectory: dict[str, Any]) -> dict[str, Any]:
    """Execute one public reference trajectory and return checks + evidence."""
    replay = LocalWebReplay(trajectory.get("website"))
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: Any) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    actions = list(trajectory.get("action_reprs") or [])
    check("reference_actions_present", bool(actions), len(actions))
    check(
        "reference_length_matches",
        len(actions) == int(trajectory.get("reference_length", -1)),
        {"actions": len(actions), "expected": trajectory.get("reference_length")},
    )

    parsed: list[dict[str, Any]] = []
    parse_error = None
    for action_repr in actions:
        try:
            parsed.append(parse_action(action_repr))
        except ValueError as exc:
            parse_error = str(exc)
            break
    check("all_actions_parse", parse_error is None, parse_error or len(parsed))

    execution_error = None
    if parse_error is None:
        for action_repr in actions:
            try:
                replay.execute(action_repr)
            except ValueError as exc:
                execution_error = str(exc)
                break
    check("all_actions_execute", execution_error is None, execution_error or len(replay.steps))
    check(
        "trajectory_has_state_change",
        replay.state["mutations"] > 0,
        {"mutations": replay.state["mutations"]},
    )

    expected_last = parsed[-1] if parsed else None
    actual_last = replay.steps[-1] if replay.steps else None
    terminal_ok = bool(
        expected_last
        and actual_last
        and actual_last["op"] == expected_last["op"]
        and actual_last["effective_target"]
        == (expected_last["target"] or actual_last["effective_target"])
        and actual_last["value"] == expected_last["value"]
    )
    check(
        "terminal_action_reached",
        terminal_ok,
        {
            "expected": expected_last,
            "actual": (
                {k: actual_last[k] for k in ("op", "target", "value")}
                if actual_last
                else None
            ),
        },
    )
    check(
        "public_reference_provenance",
        bool(trajectory.get("source_annotation_id") and trajectory.get("source_split"))
        and float(trajectory.get("match_score") or 0.0) >= 0.8,
        {
            "split": trajectory.get("source_split"),
            "annotation_id": trajectory.get("source_annotation_id"),
            "match_score": trajectory.get("match_score"),
        },
    )

    passed = all(item["ok"] for item in checks)
    return {
        "task_id": trajectory["task_id"],
        "website": trajectory.get("website"),
        "difficulty": trajectory.get("difficulty"),
        "status": "passed" if passed else "failed",
        "score": 1.0 if passed else 0.0,
        "checks": checks,
        "steps": replay.steps,
        "final_state": {
            "url": replay.state["url"],
            "clicks": len(replay.state["clicks"]),
            "fields": replay.state["fields"],
            "selections": replay.state["selections"],
            "entered": replay.state["entered"],
            "mutations": replay.state["mutations"],
        },
    }


def build_scenarios(trajectories: dict[str, Any]) -> dict[str, Any]:
    """Create the local scenario catalog from reviewed public trajectories."""
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    outcomes = baseline.get("outcomes", {})
    scenarios = []
    for trajectory in trajectories["trajectories"]:
        task_id = trajectory["task_id"]
        scenarios.append(
            {
                "id": f"OMW-{len(scenarios) + 1:03d}",
                "task_id": task_id,
                "instruction": trajectory["instruction"],
                "difficulty": trajectory["difficulty"],
                "website": trajectory.get("website"),
                "reference_length": trajectory["reference_length"],
                "source_split": trajectory["source_split"],
                "source_annotation_id": trajectory["source_annotation_id"],
                "match_score": trajectory["match_score"],
                "baseline_agents": sorted((outcomes.get(task_id) or {}).keys()),
                "status": "pending",
                "score": None,
                "run_id": None,
                "checks_passed": 0,
            }
        )
    return {
        "suite": "online-mind2web",
        "official": False,
        "scoring_mode": "internal_scenario",
        "trajectory_mode": "public_reference_replay",
        "source": trajectories["source"],
        "scenario_count": len(scenarios),
        "scenarios": scenarios,
    }


def write_scenarios(document: dict[str, Any], path: Path | str | None = None) -> None:
    destination = Path(path) if path is not None else SCENARIO_PATH
    destination.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def run_local_scenarios(
    run_id: str | None = None,
    *,
    write_ledger: bool = True,
    scenario_path: Path | str | None = None,
) -> dict[str, Any]:
    """Replay every reviewed reference trajectory and record local results."""
    trajectories = load_reference_trajectories()
    scenario_doc = load_local_scenarios(scenario_path)
    by_task = {row["task_id"]: row for row in trajectories["trajectories"]}
    run_id = run_id or "omwlocal-" + datetime.now().strftime("%Y%m%dT%H%M%S")
    created_at = _now()

    results = []
    for scenario in scenario_doc["scenarios"]:
        trajectory = by_task[scenario["task_id"]]
        replay = replay_trajectory(trajectory)
        baseline_ok = bool(scenario.get("baseline_agents"))
        replay["checks"].append(
            {
                "name": "public_human_baseline_available",
                "ok": baseline_ok,
                "detail": scenario.get("baseline_agents"),
            }
        )
        passed = all(item["ok"] for item in replay["checks"])
        replay["status"] = "passed" if passed else "failed"
        replay["score"] = 1.0 if passed else 0.0
        replay["checks_passed"] = sum(1 for item in replay["checks"] if item["ok"])
        results.append(replay)

        scenario["status"] = replay["status"]
        scenario["score"] = replay["score"]
        scenario["run_id"] = run_id
        scenario["checks_passed"] = replay["checks_passed"]

        if write_ledger:
            append_result(
                {
                    "run_id": run_id,
                    "suite": "online-mind2web",
                    "task_id": scenario["task_id"],
                    "route_id": "OMW-LOCAL-REPLAY",
                    "project": "benchmark",
                    "lever_ids": ["LE-04"],
                    "owner_layer": "HARNESS",
                    "capability_tags": ["web_replay"],
                    "status": replay["status"],
                    "score": replay["score"],
                    "metric": "local_reference_replay_pass",
                    "scoring_mode": "internal_scenario",
                    "official": False,
                    "details": {
                        "scenario_id": scenario["id"],
                        "difficulty": scenario["difficulty"],
                        "website": scenario.get("website"),
                        "source_split": scenario["source_split"],
                        "source_annotation_id": scenario["source_annotation_id"],
                        "trajectory_steps": len(replay["steps"]),
                        "checks": replay["checks"],
                        "final_state": replay["final_state"],
                    },
                    "created_at": created_at,
                }
            )

    passed_count = sum(1 for row in results if row["status"] == "passed")
    stratified = post_stratified_metrics(results)
    record = {
        "run_id": run_id,
        "created_at": created_at,
        "suite": "online-mind2web",
        "official": False,
        "official_score": None,
        "scoring_mode": "internal_scenario",
        "trajectory_mode": "public_reference_replay",
        "scenario_count": len(results),
        "passed_count": passed_count,
        "failed_count": len(results) - passed_count,
        "score": round(passed_count / len(results), 4) if results else 0.0,
        "all_passed": passed_count == len(results),
        **stratified,
        "source": trajectories["source"],
        "scenarios": [
            {
                "task_id": row["task_id"],
                "difficulty": row["difficulty"],
                "status": row["status"],
                "score": row["score"],
                "checks_passed": row["checks_passed"],
                "checks_total": len(row["checks"]),
                "trajectory_steps": len(row["steps"]),
            }
            for row in results
        ],
    }
    if write_ledger:
        LOCAL_RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOCAL_RUN_LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        write_scenarios(scenario_doc, scenario_path)
    return record


def read_local_runs() -> list[dict[str, Any]]:
    if not LOCAL_RUN_LOG.exists():
        return []
    return [
        json.loads(line)
        for line in LOCAL_RUN_LOG.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def latest_local_summary() -> dict[str, Any] | None:
    runs = read_local_runs()
    if not runs:
        return None
    last = runs[-1]
    return {
        "run_id": last["run_id"],
        "scenario_count": last["scenario_count"],
        "passed_count": last["passed_count"],
        "all_passed": last["all_passed"],
        "score": last["score"],
        "post_stratified_score": last.get("post_stratified_score"),
        "kish_ess": last.get("kish_ess"),
        "official": False,
        "official_score": None,
        "trajectory_mode": last["trajectory_mode"],
    }
