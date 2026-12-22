"""L1_SCHEMA_DET — local deterministic task specification audit.

Applies a transparent set of deterministic checkpoints to every one of the 430
official task items (from ``suites/*/task_catalog.json``):

- instruction present,
- official rubric script sha256 matches + verification nodes exist (Mind2Web 2),
- instruction is non-trivial (Online-Mind2Web),
- task_class / sha256 present (OSWorld),
- axis / track present (Minecraft).

``local_deterministic_score = 100 * passed / total`` per suite and
``schema_complete`` says whether the L1 specification audit is complete.  This
is **not** a performance score and must never be compared with a leaderboard
#1 target: the official scorers are LLM judges (Mind2Web 2 Verifier, WebJudge)
or gated evaluators, and remain unrun.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .loop_record import record_execution
from .manifest import REPO_ROOT
from .task_list import task_list_items
from .tasks import load_catalog

LOCAL_DETERMINISTIC_PATH = REPO_ROOT / "contracts" / "local_deterministic_scoring_v1.json"
LOCAL_DETERMINISTIC_LOG = REPO_ROOT / "ledger" / "local_deterministic_scores.jsonl"

DET_ORDER = ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]


def load_deterministic_spec(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else LOCAL_DETERMINISTIC_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def _catalog_map(suite: str) -> dict[str, dict[str, Any]]:
    return {task["id"]: task for task in load_catalog(suite).get("tasks", [])}


def _check(item: dict[str, Any], catalog_row: dict[str, Any], cp: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    kind = cp.get("kind")

    if kind == "field_nonempty":
        value = catalog_row.get(cp["field"])
        return bool(value), {"field": cp["field"], "present": bool(value)}

    if kind == "rubric_sha":
        ok = bool(item.get("rubric_available")) and bool(item.get("rubric_sha_matches"))
        return ok, {
            "rubric_available": bool(item.get("rubric_available")),
            "rubric_sha_matches": bool(item.get("rubric_sha_matches")),
        }

    if kind == "rubric_nodes_gt0":
        nodes = int(item.get("rubric_nodes", 0))
        return nodes > 0, {"rubric_nodes": nodes}

    if kind == "leaf_criteria_gt0":
        leafs = int((item.get("rubric_node_types") or {}).get("add_leaf", 0))
        return leafs > 0, {"add_leaf": leafs}

    if kind == "instruction_length_ge_20":
        length = len(str(catalog_row.get("instruction") or ""))
        return length >= 20, {"length": length}

    return False, {"error": f"unknown checkpoint kind: {kind}"}


def deterministic_report(suite: str | None = None) -> list[dict[str, Any]]:
    spec = load_deterministic_spec()
    items = task_list_items()
    names = [suite] if suite else [name for name in DET_ORDER if name in spec["suites"]]
    required = float(spec.get("schema_completeness_required", 100.0))

    rows: list[dict[str, Any]] = []
    for name in names:
        suite_items = [item for item in items if item["suite"] == name]
        catalog = _catalog_map(name)
        checkpoints = spec["suites"][name]["checkpoints"]
        passed = 0
        total = 0
        per_task: list[dict[str, Any]] = []
        for item in suite_items:
            row = catalog.get(item["task_id"], {})
            task_passed = 0
            for cp in checkpoints:
                ok, evidence = _check(item, row, cp)
                total += 1
                if ok:
                    passed += 1
                    task_passed += 1
            per_task.append(
                {"task_id": item["task_id"], "passed": task_passed, "total": len(checkpoints)}
            )
        score = round(100.0 * passed / total, 2) if total else 0.0
        rows.append(
            {
                "suite": name,
                "scoring_tier": "L1_SCHEMA_DET",
                "task_count": len(suite_items),
                "checkpoints_total": total,
                "checkpoints_passed": passed,
                "local_deterministic_score": score,
                "schema_completeness_required": required,
                "schema_complete": score >= required,
                "leaderboard_comparison_allowed": False,
                "target_metric": None,
                "target_value": None,
                "per_task": per_task,
                "official_leaderboard": False,
                "official_score": None,
            }
        )
    return rows


def run_all_deterministic_scores() -> dict[str, Any]:
    rows = deterministic_report()
    created_at = datetime.now(timezone.utc).isoformat()
    run_id = "localdet-" + datetime.now().strftime("%Y%m%dT%H%M%S")
    suites = [
        {
            "run_id": run_id,
            "created_at": created_at,
            "loop_id": f"LD-{index:02d}-{row['suite']}",
            **row,
        }
        for index, row in enumerate(rows, start=1)
    ]
    LOCAL_DETERMINISTIC_LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOCAL_DETERMINISTIC_LOG.open("a", encoding="utf-8") as handle:
        for record in suites:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            record_execution(
                {
                    "suite": record["suite"],
                    "task_id": f"{record['suite']}:spec_audit",
                    "run_id": run_id,
                    "status": "passed" if record["schema_complete"] else "failed",
                    "scoring_tier": "L1_SCHEMA_DET",
                    "score": record["local_deterministic_score"],
                    "official": False,
                    "official_score": None,
                }
            )
    return {
        "run_id": run_id,
        "created_at": created_at,
        "official_leaderboard": False,
        "order": [row["suite"] for row in rows],
        "suites": suites,
    }


def read_deterministic_scores() -> list[dict[str, Any]]:
    if not LOCAL_DETERMINISTIC_LOG.exists():
        return []
    return [
        json.loads(line)
        for line in LOCAL_DETERMINISTIC_LOG.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
