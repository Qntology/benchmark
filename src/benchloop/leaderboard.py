"""Leaderboard #1 targets and gap reporting.

``contracts/leaderboard_targets_v1.json`` is a 2026-12-21 snapshot of the #1
entry on each public leaderboard.  Our official score is never stored there: it
is read from ``ledger/task_results.jsonl`` (only rows with ``official: true``
and a numeric ``score`` count).  A suite with no official score has
``our_best: null`` and ``state: blocked`` — that is NOT zero points.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT
from .results import read_results

TARGETS_PATH = REPO_ROOT / "contracts" / "leaderboard_targets_v1.json"
LOOPS_PATH = REPO_ROOT / "ledger" / "leaderboard_loops.jsonl"

# README order (same as procedure.py PROCEDURE_ORDER, minus osworld-local).
LEADERBOARD_ORDER = ["mind2web2", "online-mind2web", "osworld-v2.1", "minecraft"]

NEXT_LEVER = {
    "mind2web2": "LE-13",
    "online-mind2web": "LE-13",
    "osworld-v2.1": "LE-13",
    "minecraft": "LE-01",
}

CANDIDATE_LEVERS = {
    "mind2web2": ["LE-13", "LE-12", "LE-03", "LE-04", "LE-05", "LE-07", "LE-08", "LE-11"],
    "online-mind2web": ["LE-13", "LE-09", "LE-01", "LE-05", "LE-06", "LE-03", "LE-07", "LE-08", "LE-11"],
    "osworld-v2.1": ["LE-13", "LE-01", "LE-02", "LE-05", "LE-06", "LE-03", "LE-07", "LE-08", "LE-09", "LE-10", "LE-11", "LE-12"],
    "minecraft": ["LE-01", "LE-05", "LE-06", "LE-08", "LE-10", "LE-11"],
}


def load_targets(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else TARGETS_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def _best_official(suite: str, results: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """Best official score in ledger/task_results.jsonl for this suite."""
    rows = results if results is not None else read_results()
    best: dict[str, Any] | None = None
    for row in rows:
        if row.get("suite") != suite:
            continue
        if not row.get("official"):
            continue
        score = row.get("score")
        if not isinstance(score, (int, float)):
            continue
        if best is None or score > best["score"]:
            best = {
                "score": score,
                "run_id": row.get("run_id"),
                "task_id": row.get("task_id"),
            }
    return best


def target_value_100(suite: str) -> float:
    """Leaderboard #1 target on a 0-100 scale (same scale as local scores).

    - mind2web2 success_rate 0.305 -> 30.5
    - online-mind2web average_sr 75.3 -> 75.3
    - osworld-v2.1: strictest of binaryAccuracy 44.33 and partialScore 77.67 -> 77.67
    - minecraft milestone_score_pct 30.00 -> 30.00 (CUA-bench Game TASK: MINECRAFT tab;
      the earlier 19.17 was the six-game OVERALL mean and was corrected 2026-12-22)
    """
    target = load_targets()["suites"][suite]
    leader = target["leader"]
    value = float(leader["value"])
    if target.get("metric_unit") == "fraction":
        value *= 100.0
    if suite == "osworld-v2.1":
        value = max(value, float(leader.get("partialScore", value)))
    return round(value, 2)


def leaderboard_report(suite: str | None = None) -> list[dict[str, Any]]:
    targets = load_targets()["suites"]
    names = [suite] if suite else [name for name in LEADERBOARD_ORDER if name in targets]
    rows: list[dict[str, Any]] = []
    for name in names:
        target = targets[name]
        best = _best_official(name)
        target_value = target["leader"]["value"]
        gap = None if best is None else round(target_value - best["score"], 4)
        rows.append(
            {
                "suite": name,
                "metric": target.get("primary_metric"),
                "target": target_value,
                "leader": target["leader"]["name"],
                "leader_detail": target["leader"],
                "our_best": None if best is None else best["score"],
                "our_best_run": None if best is None else best.get("run_id"),
                "gap": gap,
                "state": "no_official_score" if best is None else ("at_or_above_target" if gap <= 0 else "below_target"),
                "blocked_by": list(target.get("blocked_by", [])),
            }
        )
    return rows


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_leaderboard_loops() -> list[dict[str, Any]]:
    """One #1-target loop record per suite, in README order."""
    report = {row["suite"]: row for row in leaderboard_report()}
    records: list[dict[str, Any]] = []
    for index, suite in enumerate(LEADERBOARD_ORDER, start=1):
        row = report[suite]
        records.append(
            {
                "loop_id": f"LB-{index:02d}-{suite}",
                "suite": suite,
                "created_at": _now(),
                "target_metric": row["metric"],
                "target_value": row["target"],
                "leader": row["leader"],
                "our_best": row["our_best"],
                "gap": row["gap"],
                "state": row["state"],
                "blocked_by": row["blocked_by"],
                "next_lever": NEXT_LEVER[suite],
                "candidate_levers": CANDIDATE_LEVERS[suite],
                "gate_rule": "official native score on the same eval slice must be >= target_value",
            }
        )
    return records


def append_leaderboard_loops(path: Path | str | None = None) -> list[dict[str, Any]]:
    destination = Path(path) if path is not None else LOOPS_PATH
    records = build_leaderboard_loops()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return records


def read_leaderboard_loops(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else LOOPS_PATH
    if not source.exists():
        return []
    return [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
