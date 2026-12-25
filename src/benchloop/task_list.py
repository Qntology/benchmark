"""Official task-list coverage for the four leaderboard suites.

The previous ``local_scoring`` qualification measured harness readiness (manifest,
catalog, N:N cargo tests).  This module instead loads the **actual official task
items** from ``suites/*/task_catalog.json`` (10 + 300 + 108 + 12 = 430) and records,
per item, what is locally available for scoring:

- instruction / task description availability,
- official rubric availability (Mind2Web 2 dev eval script + sha256),
- whether the task can be scored locally today (never "ready" while the official
  harness is blocked).

It is a coverage ledger, not a score.  ``official_score`` stays null until an
official scorer runs (docs/SCORING_POLICY.md).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT
from .tasks import load_catalog

TASK_LIST_LEDGER = REPO_ROOT / "ledger" / "task_list_coverage.jsonl"
TASK_ITEMS_LEDGER = REPO_ROOT / "ledger" / "task_list_items.jsonl"
# The public checkout is not on every machine; what needs it says so instead of failing.
MIND2WEB2_REPO = Path(os.environ.get("BENCHLOOP_MIND2WEB2_ROOT") or r"C:\Users\HP\bench\Mind2Web-2")

OFFICIAL_SUITE_ORDER = ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]

_NODE_RE = re.compile(r"evaluator\.(add_[A-Za-z_]+)\(")

_BLOCKERS = {
    "mind2web2": ["OPENAI_API_KEY (official Agent-as-a-Judge run_eval.py)"],
    "online-mind2web": [
        "trajectories (screenshots/result.json) not available",
        "OPENAI_API_KEY (WebJudge GPT-6 Luna)",
        "gated dataset osunlp/Online-Mind2Web",
    ],
    "osworld-v2.1": [
        "instruction gated (xlangai/osworld_v2_tasks)",
        "OSWorld v2.1 VM (no-VM 결정)",
    ],
    "minecraft": [
        "MC-01..12 not_claimed (planned owner tests 24개 없음)",
        "continual-harness 환경 어댑터",
    ],
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _mind2web2_items() -> list[dict[str, Any]]:
    tasks = load_catalog("mind2web2").get("tasks", [])
    items: list[dict[str, Any]] = []
    for task in tasks:
        script = MIND2WEB2_REPO / task["script"]
        script_exists = script.is_file()
        sha_ok = script_exists and _sha256(script) == task.get("script_sha256")
        node_types: dict[str, int] = {}
        if script_exists:
            text = script.read_text(encoding="utf-8")
            node_types = dict(Counter(_NODE_RE.findall(text)))
        items.append(
            {
                "suite": "mind2web2",
                "task_id": task["id"],
                "instruction_available": bool(task.get("task_description")),
                "rubric_available": sha_ok,
                "rubric_script": task.get("script"),
                "rubric_sha_matches": sha_ok,
                "rubric_nodes": sum(node_types.values()),
                "rubric_node_types": node_types,
                "local_status": "blocked_llm_judge" if sha_ok else "blocked_no_rubric",
                "blocked_by": list(_BLOCKERS["mind2web2"]),
            }
        )
    return items


def _online_mind2web_items() -> list[dict[str, Any]]:
    return [
        {
            "suite": "online-mind2web",
            "task_id": task["id"],
            "instruction_available": bool(task.get("instruction")),
            "rubric_available": False,
            "local_status": "blocked_no_trajectory",
            "blocked_by": list(_BLOCKERS["online-mind2web"]),
        }
        for task in load_catalog("online-mind2web").get("tasks", [])
    ]


def _osworld_items() -> list[dict[str, Any]]:
    return [
        {
            "suite": "osworld-v2.1",
            "task_id": task["id"],
            "instruction_available": False,
            "rubric_available": False,
            "task_class": task.get("task_class"),
            "sha256": task.get("sha256"),
            "size": task.get("size"),
            "offline": task.get("offline"),
            "local_status": "blocked_gated_instruction",
            "blocked_by": list(_BLOCKERS["osworld-v2.1"]),
        }
        for task in load_catalog("osworld-v2.1").get("tasks", [])
    ]


def _minecraft_items() -> list[dict[str, Any]]:
    return [
        {
            "suite": "minecraft",
            "task_id": task["id"],
            "instruction_available": False,
            "axis_available": bool(task.get("axis")),
            "rubric_available": False,
            "track": task.get("track"),
            "axis": task.get("axis"),
            "local_status": "design_only_not_claimed",
            "blocked_by": list(_BLOCKERS["minecraft"]),
        }
        for task in load_catalog("minecraft").get("tasks", [])
    ]


def task_list_items() -> list[dict[str, Any]]:
    """All 430 official task items with local scoring availability."""
    return (
        _mind2web2_items()
        + _online_mind2web_items()
        + _osworld_items()
        + _minecraft_items()
    )


def task_list_coverage() -> dict[str, Any]:
    """Aggregate per-suite task-list coverage."""
    items = task_list_items()
    suites: list[dict[str, Any]] = []
    for suite in OFFICIAL_SUITE_ORDER:
        rows = [row for row in items if row["suite"] == suite]
        suites.append(
            {
                "suite": suite,
                "task_count": len(rows),
                "instruction_available": sum(1 for row in rows if row.get("instruction_available")),
                "rubric_available": sum(1 for row in rows if row.get("rubric_available")),
                "locally_runnable": sum(
                    1 for row in rows if str(row.get("local_status", "")).startswith("ready")
                ),
                "rubric_nodes_total": sum(int(row.get("rubric_nodes", 0)) for row in rows),
                "local_statuses": sorted({row.get("local_status") for row in rows}),
                "blocked_by": list(_BLOCKERS[suite]),
            }
        )

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": "tasklist-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "scope": "official task items from suites/*/task_catalog.json (all suites)",
        "totals": {
            "tasks": len(items),
            "instruction_available": sum(1 for row in items if row.get("instruction_available")),
            "rubric_available": sum(1 for row in items if row.get("rubric_available")),
            "locally_runnable": sum(
                1 for row in items if str(row.get("local_status", "")).startswith("ready")
            ),
            "rubric_nodes_total": sum(int(row.get("rubric_nodes", 0)) for row in items),
        },
        "suites": suites,
        "official_score": None,
    }


def write_task_list_coverage() -> dict[str, Any]:
    """Write the per-item snapshot + append one aggregate record to ledger."""
    items = task_list_items()
    record = task_list_coverage()
    TASK_ITEMS_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with TASK_ITEMS_LEDGER.open("w", encoding="utf-8") as handle:
        for item in items:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
    with TASK_LIST_LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def read_task_list_coverage() -> list[dict[str, Any]]:
    if not TASK_LIST_LEDGER.exists():
        return []
    return [
        json.loads(line)
        for line in TASK_LIST_LEDGER.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
