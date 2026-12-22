"""Sequential benchmark procedure runner.

Runs the *procedure preconditions* for every suite in manifest order and writes
one record to ``ledger/procedure_runs.jsonl``.  It never invents a score: when a
suite cannot run (gated dataset, missing API key, VM-only), the record says
``blocked`` and names the requirement.  Each suite now has a local executable track: Mind2Web 2 calibrated dev-4,
Online-Mind2Web public reference replay, OSWorld v2.1 public-showcase local
scenarios, OSWorld-local app scenarios, and the Minecraft local sim.  Official
preconditions remain visible as blocked steps; they are never reported as
official scores.

Order (README): mind2web2 -> online-mind2web -> osworld-v2.1 -> osworld-local
-> minecraft.  ``osworld-v2.1`` and ``osworld-local`` share order 3.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .capabilities import routes_for_task, suite_task_ids, task_capability_tags
from .loop_record import record_execution
from .manifest import REPO_ROOT, load_manifests, validate_manifest
from .results import read_results
from .scenarios import load_scenarios
from .scorer import load_scorer_registry, missing_requirements
from .tasks import load_catalog

PROCEDURE_LOG = REPO_ROOT / "ledger" / "procedure_runs.jsonl"

# README order: 1) Mind2Web 2 -> 2) Online-Mind2Web v2 -> 3) OSWorld v2.1
# (official, on hold) -> OSWorld-local (unofficial) -> 4) Minecraft.
PROCEDURE_ORDER = [
    "mind2web2",
    "online-mind2web",
    "osworld-v2.1",
    "osworld-local",
    "minecraft",
]

# Outcomes that mean "the local executable track passed" (never an official
# leaderboard score).
LOCAL_PASS_OUTCOMES = {
    "local_subset_target_met",
    "local_scenarios_executed",
    "executed",
    "local_sim_executed",
}

LOCAL_SCORING_TIERS = {
    "mind2web2": "L5_CALIBRATED_JUDGE",
    "online-mind2web": "L2_REPLAY_FUNC",
    "osworld-v2.1": "L3_APP_HARNESS",
    "osworld-local": "L3_APP_HARNESS",
    "minecraft": "L2_REPLAY_FUNC",
}

# Requirements that cannot be satisfied on this host (2026-12-21).
REQUIREMENTS = {
    "mind2web2": [
        "gated HF dataset osunlp/Mind2Web-2 (dev eval scripts 10개만 공개)",
        "OPENAI_API_KEY for the official Agent-as-a-Judge scorer (run_eval.py)",
    ],
    "online-mind2web": [
        "gated HF dataset osunlp/Online-Mind2Web",
        "OPENAI_API_KEY for the WebJudge GPT-6 Luna scorer (src/run.py)",
    ],
    "osworld-v2.1": [
        "gated task classes xlangai/osworld_v2_tasks",
        "OSWorld v2.1 VM (no-VM 결정으로 공식 트랙 보류)",
    ],
    "minecraft": [
        "MC-01..12 소유 테스트 미구현 (not_claimed, planned_test 24개)",
        "continual-harness 환경 어댑터 (원본 포켓몬 스택)",
    ],
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _latest_osworld_local() -> dict[str, Any]:
    """Latest task_results per osworld-local scenario id."""
    latest: dict[str, dict[str, Any]] = {}
    for result in read_results():
        if result.get("suite") == "osworld-local":
            latest[result.get("task_id")] = result
    return latest


def _latest_mind2web2_local() -> dict[str, Any] | None:
    path = REPO_ROOT / "ledger" / "local_benchmark_runs.jsonl"
    if not path.exists():
        return None
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return rows[-1] if rows else None


def _latest_online_local() -> dict[str, Any] | None:
    from .online_local import latest_local_summary

    return latest_local_summary()


def _latest_osworld_v21_local() -> dict[str, Any] | None:
    from .osworld_v21_local import latest_local_summary

    return latest_local_summary()


def _catalog_count(suite: str) -> int:
    if suite == "osworld-local":
        return len(load_scenarios())
    return len(load_catalog(suite).get("tasks", []))


def _capability_coverage(suite: str) -> dict[str, Any]:
    ids = suite_task_ids(suite)
    with_tags = 0
    with_route = 0
    for task_id in ids:
        try:
            tags = task_capability_tags(suite, task_id)
        except KeyError:
            tags = []
        if tags:
            with_tags += 1
        if tags and routes_for_task(suite, task_id):
            with_route += 1
    return {"tasks": len(ids), "with_tags": with_tags, "with_route": with_route}


def _step(name: str, status: str, **detail: Any) -> dict[str, Any]:
    return {"name": name, "status": status, "detail": detail}


def run_suite(suite: str, manifests: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    manifests = manifests or load_manifests()
    manifest = manifests[suite]
    steps: list[dict[str, Any]] = []

    errors = validate_manifest(manifest)
    steps.append(
        _step("manifest", "failed" if errors else "passed", errors=errors, order=manifest.get("order"))
    )
    try:
        from .rust_pins import cached_pin_report
        from .tier0_guard import cached_adapter_report, cached_tier0_report

        pin_report = cached_pin_report()
        steps.append(
            _step(
                "rust_pins",
                "passed" if pin_report["ok"] else "failed",
                checks=pin_report["checks"],
            )
        )
        tier0 = cached_tier0_report()
        steps.append(
            _step(
                "tier0_airgap",
                "passed" if tier0["ok"] else "failed",
                checks=tier0["checks"],
            )
        )
        adapters = cached_adapter_report()
        steps.append(
            _step(
                "rust_adapters",
                "passed" if adapters["ok"] else "failed",
                checks=adapters["checks"],
            )
        )
    except Exception as exc:  # pragma: no cover - defensive for missing workspaces
        steps.append(_step("rust_workspace_guards", "failed", error=str(exc)))

    count = _catalog_count(suite)
    steps.append(
        _step(
            "catalog",
            "passed" if count else "failed",
            count=count,
            official=manifest.get("official"),
            scoring_mode=manifest.get("scoring_mode"),
        )
    )

    coverage = _capability_coverage(suite)
    if suite == "osworld-v2.1":
        # instruction gated -> capability tag stays "unclassified" by design.
        cap_status = "expected_gap"
    else:
        cap_status = "passed" if coverage["with_route"] == coverage["tasks"] else "failed"
    steps.append(_step("capability_route", cap_status, **coverage))

    scorer = load_scorer_registry()["suites"][suite]
    missing_env = missing_requirements(suite)
    steps.append(
        _step(
            "scorer_registry",
            "passed",
            registry_status=scorer.get("status"),
            entrypoint=scorer.get("entrypoint"),
            missing_env=missing_env,
            command_verified=bool(scorer.get("command")),
        )
    )

    outcome = "blocked"
    blocked_reason: str | None = None

    if suite == "mind2web2":
        cwd = Path(scorer.get("cwd", ""))
        script = cwd / "run_eval.py" if str(cwd) else None
        script_ok = bool(script and script.is_file())
        steps.append(
            _step(
                "official_scorer_preflight",
                "blocked" if missing_env or not script_ok else "passed",
                script=str(script) if script else None,
                script_exists=script_ok,
                missing_env=missing_env,
            )
        )
        official_reason = (
            "missing OPENAI_API_KEY (official run_eval.py judge)" if missing_env else None
        ) or ("gated dataset: answer/eval inputs are not available" if not script_ok else "gated dataset")
        local = _latest_mind2web2_local()
        if local and local.get("target_met_on_local_subset"):
            steps.append(
                _step(
                    "local_calibrated_dev4",
                    "passed",
                    run_id=local.get("run_id"),
                    track=local.get("track"),
                    metrics=local.get("metrics"),
                    official=False,
                    official_score=None,
                    state=local.get("state"),
                )
            )
            outcome = "local_subset_target_met"
            blocked_reason = None
        else:
            steps.append(_step("local_calibrated_dev4", "pending"))
            outcome = "blocked"
            blocked_reason = official_reason

    elif suite == "online-mind2web":
        cwd = Path(scorer.get("cwd", ""))
        script = cwd / "src" / "run.py" if str(cwd) else None
        script_ok = bool(script and script.is_file())
        raw_judge_model = (scorer.get("defaults") or {}).get("judge_model")
        judge_model = raw_judge_model
        judge_model_error = None
        if raw_judge_model:
            try:
                from .upstream_guard import normalize_judge_model

                judge_model = normalize_judge_model(str(raw_judge_model))
            except Exception as exc:
                judge_model_error = str(exc)
        steps.append(
            _step(
                "official_scorer_preflight",
                "blocked" if missing_env or not script_ok else "passed",
                script=str(script) if script else None,
                script_exists=script_ok,
                missing_env=missing_env,
                judge_model=judge_model,
                judge_model_error=judge_model_error,
            )
        )
        official_reason = (
            "missing OPENAI_API_KEY (WebJudge GPT-6 Luna)" if missing_env else None
        ) or ("gated dataset: trajectories are not available" if not script_ok else "gated dataset")
        local = _latest_online_local()
        if local and local.get("all_passed"):
            steps.append(
                _step(
                    "local_reference_replay",
                    "passed",
                    run_id=local.get("run_id"),
                    scenarios=local.get("scenario_count"),
                    passed=local.get("passed_count"),
                    score=local.get("score"),
                    trajectory_mode=local.get("trajectory_mode"),
                    official=False,
                    official_score=None,
                )
            )
            outcome = "local_scenarios_executed"
            blocked_reason = None
        else:
            steps.append(
                _step(
                    "local_reference_replay",
                    "pending" if not local else "failed",
                    **(local or {}),
                )
            )
            outcome = "blocked"
            blocked_reason = official_reason

    elif suite == "osworld-v2.1":
        steps.append(
            _step(
                "official_task_runtime",
                "blocked",
                reason="official_on_hold_vm_required (gated task classes + VM)",
            )
        )
        official_reason = "official_on_hold_vm_required: gated task classes + VM required"
        local = _latest_osworld_v21_local()
        if local and local.get("all_passed"):
            steps.append(
                _step(
                    "local_public_showcase_scenarios",
                    "passed",
                    run_id=local.get("run_id"),
                    scenarios=local.get("scenario_count"),
                    passed=local.get("passed_count"),
                    score=local.get("score"),
                    official=False,
                    official_score=None,
                )
            )
            outcome = "local_scenarios_executed"
            blocked_reason = None
        else:
            steps.append(
                _step(
                    "local_public_showcase_scenarios",
                    "pending" if not local else "failed",
                    **(local or {}),
                )
            )
            outcome = "blocked"
            blocked_reason = official_reason

    elif suite == "osworld-local":
        latest = _latest_osworld_local()
        passed = sorted(tid for tid, res in latest.items() if res.get("status") == "passed")
        failed = sorted(tid for tid, res in latest.items() if res.get("status") == "failed")
        errored = sorted(tid for tid, res in latest.items() if res.get("status") == "error")
        steps.append(
            _step(
                "internal_scenario_results",
                "passed" if passed else "pending",
                scenarios=count,
                passed=passed,
                failed=failed,
                error=errored,
                latest_run={tid: latest[tid].get("run_id") for tid in sorted(latest)},
            )
        )
        if passed:
            outcome = "executed"
            blocked_reason = None
        else:
            outcome = "blocked"
            blocked_reason = "no passed osworld-local scenario result in ledger/task_results.jsonl"

    elif suite == "minecraft":
        steps.append(
            _step(
                "mc_harness_contract",
                "design_only",
                contract="../premium-discount/contracts/benchmark_mc_harness_v1.json",
                not_claimed="MC-01..MC-12",
                planned_owner_tests=24,
            )
        )
        baseline = (manifest.get("implementation") or {}).get("local_baseline") or {}
        if baseline:
            steps.append(
                _step(
                    "minecraft_like_local_sim_baseline",
                    "passed" if baseline.get("all_seeds_reached_13") else "pending",
                    interface_mode=baseline.get("interface_mode"),
                    score_pct=baseline.get("score_pct"),
                    seeds=baseline.get("seeds"),
                    official=False,
                    official_score=None,
                    ledger=baseline.get("ledger"),
                    note="LOCAL simulator baseline only; not an official CUA-bench Game score",
                )
            )
            outcome = "local_sim_executed"
            blocked_reason = "official CUA-bench Game Minecraft trial + native grader not run"
        else:
            outcome = "design_only"
            blocked_reason = "MC-01..12 not_claimed (24 planned owner tests absent)"

    # L0 is fail-closed: a failed precondition step (manifest, rust_pins,
    # tier0_airgap, rust_adapters, catalog, capability_route, or a local
    # execution step) blocks the suite outcome.  Before 2026-12-22 the
    # outcome was computed independently of these steps, so a red pin check
    # could still be recorded as "local_subset_target_met".
    failed_steps = [step["name"] for step in steps if step.get("status") == "failed"]
    if failed_steps:
        outcome = "blocked"
        blocked_reason = "L0 precondition failed: " + ", ".join(failed_steps)

    return {
        "suite": suite,
        "order": manifest.get("order"),
        "official": manifest.get("official"),
        "scoring_mode": manifest.get("scoring_mode"),
        "manifest_status": manifest.get("status"),
        "outcome": outcome,
        "local_track_passed": outcome in LOCAL_PASS_OUTCOMES,
        "precondition_failed": bool(failed_steps),
        "precondition_failed_steps": failed_steps,
        "blocked_reason": blocked_reason,
        "requirements": REQUIREMENTS.get(suite, []),
        "steps": steps,
    }


def run_all_procedures() -> dict[str, Any]:
    """Run every suite's procedure in order and append one record to the ledger."""
    from .nn_scenarios import verify_registry

    manifests = load_manifests()
    order = [suite for suite in PROCEDURE_ORDER if suite in manifests]
    order += sorted(set(manifests) - set(order))
    nn_report = verify_registry()
    suites = [run_suite(suite, manifests) for suite in order]
    record = {
        "run_id": "benchproc-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "procedure": "benchmark_procedure_v1",
        "created_at": _now(),
        "order": order,
        "nn_registry_ok": nn_report["ok"],
        "nn_registry_families": len(nn_report["families"]),
        "all_local_tracks_passed": all(
            suite.get("local_track_passed") for suite in suites
        ),
        "suites": suites,
    }
    PROCEDURE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with PROCEDURE_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    for suite in suites:
        record_execution(
            {
                "suite": suite["suite"],
                "task_id": f"{suite['suite']}:procedure",
                "run_id": record["run_id"],
                "status": "passed" if suite.get("local_track_passed") else "blocked",
                "scoring_tier": LOCAL_SCORING_TIERS.get(suite["suite"], "L0_PRECOND"),
                "official": False,
                "official_score": None,
                "outcome": suite.get("outcome"),
            }
        )
    return record


def read_procedure_runs() -> list[dict[str, Any]]:
    if not PROCEDURE_LOG.exists():
        return []
    return [
        json.loads(line)
        for line in PROCEDURE_LOG.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
