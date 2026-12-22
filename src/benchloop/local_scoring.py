"""Local leaderboard qualification scoring (NOT an official score).

When the official harness cannot run (Docker/VM, gated datasets, LLM judge keys),
this module computes a transparent **local qualification score** for each suite
from checks that actually ran on this host:

- the latest ``ledger/procedure_runs.jsonl`` record (manifest/catalog/capability),
- ``ledger/nn_test_runs.jsonl`` (owner cargo tests PASS),
- public dev eval scripts present,
- official scorer command registered + script exists,
- the MC harness contract file.

The score is 0-100 (weighted pass ratio).  It is an L0_PRECOND precondition
completeness score only; leaderboard comparison is forbidden
(leaderboard_comparison_allowed:false).  It is explicitly *not* an official
leaderboard score: see docs/SCORING_POLICY.md and docs/LOCAL_SCORING_DESIGN.md.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .loop_record import record_execution, run_events_path_for
from .manifest import REPO_ROOT
from .procedure import read_procedure_runs
from .scorer import load_scorer_registry

LOCAL_SCORING_PATH = REPO_ROOT / "contracts" / "local_scoring_v1.json"
LOCAL_QUALIFICATION_LOG = REPO_ROOT / "ledger" / "local_qualifications.jsonl"
NN_TEST_RUNS_PATH = REPO_ROOT / "ledger" / "nn_test_runs.jsonl"

QUALIFICATION_ORDER = ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]


def load_local_scoring(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else LOCAL_SCORING_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _latest_procedure_by_suite() -> dict[str, dict[str, Any]]:
    runs = read_procedure_runs()
    if not runs:
        return {}
    latest = runs[-1]
    return {suite.get("suite"): suite for suite in latest.get("suites", [])}


def _latest_nn_runs_by_family() -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in _read_jsonl(NN_TEST_RUNS_PATH):
        family = row.get("family")
        if family:
            latest[family] = row
    return latest


def _context() -> dict[str, Any]:
    return {
        "procedure": _latest_procedure_by_suite(),
        "nn": _latest_nn_runs_by_family(),
        "scorers": load_scorer_registry().get("suites", {}),
    }


def evaluate_check(suite: str, check: dict[str, Any], ctx: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    """Evaluate one qualification check from live local evidence."""
    kind = check.get("kind")

    if kind == "procedure_step":
        proc = ctx["procedure"].get(suite)
        if not proc:
            return False, {"error": "no procedure record for suite"}
        steps = [s for s in proc.get("steps", []) if s.get("name") == check["step"]]
        if not steps:
            return False, {"error": f"step not found: {check['step']}"}
        status = steps[0].get("status")
        return status == "passed", {"step": check["step"], "status": status}

    if kind == "nn_family":
        rec = ctx["nn"].get(check["family"])
        if not rec:
            return False, {"error": f"no nn test run for {check['family']}"}
        return rec.get("status") == "PASS", {
            "family": check["family"],
            "status": rec.get("status"),
            "run_id": rec.get("run_id"),
        }

    if kind == "dev_scripts":
        directory = Path(check["dir"])
        count = len(list(directory.glob(check["glob"]))) if directory.is_dir() else 0
        return count >= int(check["min"]), {"dir": str(directory), "count": count, "min": check["min"]}

    if kind == "scorer_command":
        entry = ctx["scorers"].get(suite, {})
        command = entry.get("command")
        entrypoint = entry.get("entrypoint")
        cwd = Path(entry.get("cwd") or "")
        script = (cwd / entrypoint) if entrypoint and cwd else None
        script_exists = bool(script and script.is_file())
        return bool(command) and script_exists, {
            "command_registered": bool(command),
            "entrypoint": entrypoint,
            "script": str(script) if script else None,
            "script_exists": script_exists,
        }

    if kind == "contract_file":
        path = (REPO_ROOT / check["path"]).resolve()
        if not path.is_file():
            return False, {"path": str(path), "exists": False}
        data = json.loads(path.read_text(encoding="utf-8"))
        cases = len(data.get("cases", []))
        return cases >= int(check["min_cases"]), {"path": str(path), "cases": cases}

    return False, {"error": f"unknown check kind: {kind}"}


def local_qualification_report(suite: str | None = None) -> list[dict[str, Any]]:
    doc = load_local_scoring()
    ctx = _context()
    names = [suite] if suite else [name for name in QUALIFICATION_ORDER if name in doc["suites"]]
    rows: list[dict[str, Any]] = []
    for name in names:
        spec = doc["suites"][name]
        results: list[dict[str, Any]] = []
        passed_weight = 0
        total_weight = 0
        for check in spec.get("checks", []):
            ok, evidence = evaluate_check(name, check, ctx)
            weight = int(check.get("weight", 1))
            total_weight += weight
            if ok:
                passed_weight += weight
            results.append(
                {
                    "id": check.get("id"),
                    "description": check.get("description", ""),
                    "weight": weight,
                    "passed": ok,
                    "evidence": evidence,
                }
            )
        score = round(100.0 * passed_weight / total_weight, 2) if total_weight else 0.0
        rows.append(
            {
                "suite": name,
                "scoring_tier": "L0_PRECOND",
                "score_name": doc.get("score_name", "local_qualification_score"),
                "local_qualification_score": score,
                "precondition_complete_required": float(
                    doc.get("precondition_complete_required", 100.0)
                ),
                "precondition_complete": score
                >= float(doc.get("precondition_complete_required", 100.0)),
                "leaderboard_comparison_allowed": False,
                "target_metric": None,
                "target_value": None,
                "checks_passed": sum(1 for item in results if item["passed"]),
                "checks_total": len(results),
                "checks": results,
                "official_blockers": list(spec.get("official_blockers", [])),
                "official_score": None,
                "official_leaderboard": False,
            }
        )
    return rows


def run_all_qualifications(
    *,
    path: Path | str | None = None,
    run_events_path: Path | str | None = None,
) -> dict[str, Any]:
    """Evaluate all suites in README order and append to ledger."""
    rows = local_qualification_report()
    created_at = datetime.now(timezone.utc).isoformat()
    run_id = "localqual-" + datetime.now().strftime("%Y%m%dT%H%M%S")
    suites: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        record = {
            "run_id": run_id,
            "created_at": created_at,
            "loop_id": f"LQ-{index:02d}-{row['suite']}",
            **row,
        }
        suites.append(record)

    destination = Path(path) if path is not None else LOCAL_QUALIFICATION_LOG
    events_destination = run_events_path_for(destination, run_events_path=run_events_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        for record in suites:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            record_execution(
                {
                    "suite": record["suite"],
                    "task_id": f"{record['suite']}:precondition",
                    "run_id": run_id,
                    "status": "passed" if record["precondition_complete"] else "failed",
                    "scoring_tier": "L0_PRECOND",
                    "score": record["local_qualification_score"],
                    "official": False,
                    "official_score": None,
                },
                path=events_destination,
            )

    return {
        "run_id": run_id,
        "created_at": created_at,
        "official_leaderboard": False,
        "order": [row["suite"] for row in rows],
        "suites": suites,
    }


def read_local_qualifications() -> list[dict[str, Any]]:
    return _read_jsonl(LOCAL_QUALIFICATION_LOG)
