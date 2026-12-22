"""Conversation-as-LLM-judge: official rubric trees judged in this conversation.

No API calls.  A judgment record holds the official VerificationNode tree
(from the Mind2Web 2 dev eval script) with per-node verdicts decided in this
conversation (plus evidence).  ``score_tree`` mirrors the official
``mind2web2.verification_tree.VerificationNode.compute_score``:

- leaf: verdict pass -> 1.0 else 0.0
- sequential: children after the first < 1.0 are skipped (0)
- gate-then-average: if any critical child < 1.0 -> 0.0; if only critical
  children -> 1.0; else average of the non-critical children.

This is NOT the official leaderboard score (the official judge is an LLM API
call; here the judge is this conversation).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

CONVERSATION_JUDGMENT_LOG = REPO_ROOT / "ledger" / "conversation_judgments.jsonl"

REQUIRED_FIELDS = ("judgment_id", "suite", "task_id", "answer", "judge", "tree", "created_at")


def _leaf_score(node: dict[str, Any]) -> float:
    verdict = str(node.get("verdict", "")).lower()
    return 1.0 if verdict in ("pass", "passed", "true") else 0.0


def score_tree(node: dict[str, Any]) -> float:
    """Official VerificationNode.compute_score semantics."""
    children = node.get("children") or []
    if not children:
        return _leaf_score(node)

    scores = [score_tree(child) for child in children]

    if str(node.get("strategy", "parallel")).lower() == "sequential":
        valid_until = next((i for i, score in enumerate(scores) if score < 1.0), len(scores))
        scores = scores[: valid_until + 1] + [0.0] * (len(scores) - valid_until - 1)

    critical = [score for score, child in zip(scores, children) if child.get("critical")]
    soft = [score for score, child in zip(scores, children) if not child.get("critical")]

    if critical and any(score < 1.0 for score in critical):
        return 0.0
    if critical and not soft:
        return 1.0
    return sum(soft) / len(soft) if soft else 1.0


def tree_leaf_stats(node: dict[str, Any]) -> dict[str, int]:
    """Count leaves passed/failed in a judgment tree."""
    children = node.get("children") or []
    if not children:
        ok = _leaf_score(node) == 1.0
        return {"leaves": 1, "passed": int(ok), "failed": int(not ok)}
    total = {"leaves": 0, "passed": 0, "failed": 0}
    for child in children:
        stats = tree_leaf_stats(child)
        for key in total:
            total[key] += stats[key]
    return total


def first_blocking_critical_node(node: dict[str, Any]) -> dict[str, Any] | None:
    """Return the first critical node that short-circuits its parent.

    The walk mirrors ``score_tree``: a sequential node is blocked by its first
    failing child; any other node is blocked by a critical child scoring < 1.
    The returned mapping has ``id``, ``path`` (root-to-node ids) and ``score``
    so a postmortem can attribute the first blocking gate to a concrete node.
    """

    def _walk(current: dict[str, Any], path: list[Any]) -> dict[str, Any] | None:
        children = current.get("children") or []
        if not children:
            return None
        scores = [score_tree(child) for child in children]
        if str(current.get("strategy", "parallel")).lower() == "sequential":
            for child, score in zip(children, scores):
                if score < 1.0:
                    child_path = path + [child.get("id")]
                    deeper = _walk(child, child_path)
                    if deeper:
                        return deeper
                    return {"id": child.get("id"), "path": child_path, "score": score}
        for child, score in zip(children, scores):
            if child.get("critical") and score < 1.0:
                child_path = path + [child.get("id")]
                deeper = _walk(child, child_path)
                if deeper:
                    return deeper
                return {"id": child.get("id"), "path": child_path, "score": score}
        # A non-blocking subtree can still contain a critical grandchild that
        # blocks its own parent (e.g. a non-critical wrapper around a gate).
        for child, score in zip(children, scores):
            if score < 1.0:
                deeper = _walk(child, path + [child.get("id")])
                if deeper:
                    return deeper
        return None

    root_path = [node.get("id")] if node.get("id") is not None else []
    return _walk(node, root_path)


def validate_judgment(record: dict[str, Any]) -> list[str]:
    errors = [f"missing field: {field}" for field in REQUIRED_FIELDS if field not in record]
    if not isinstance(record.get("tree"), dict):
        errors.append("tree must be a dict")
    return errors


def summarize_judgment(record: dict[str, Any]) -> dict[str, Any]:
    score = score_tree(record["tree"])
    stats = tree_leaf_stats(record["tree"])
    blocking = first_blocking_critical_node(record["tree"])
    return {
        "judgment_id": record.get("judgment_id"),
        "suite": record.get("suite"),
        "task_id": record.get("task_id"),
        "score": score,
        "success": score >= 1.0,
        "leaves": stats["leaves"],
        "leaves_passed": stats["passed"],
        "leaves_failed": stats["failed"],
        "judge": record.get("judge"),
        "first_blocking_critical_node": blocking["id"] if blocking else None,
    }


def append_judgment(record: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    errors = validate_judgment(record)
    if errors:
        raise ValueError("invalid conversation judgment: " + "; ".join(errors))
    payload = dict(record)
    payload.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    payload["score"] = score_tree(payload["tree"])
    payload["success"] = payload["score"] >= 1.0
    destination = Path(path) if path is not None else CONVERSATION_JUDGMENT_LOG
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return payload


def read_judgments(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else CONVERSATION_JUDGMENT_LOG
    if not source.exists():
        return []
    return [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]


def conversation_judge_summary(judgments: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Aggregate conversation judgments in the Mind2Web 2 leaderboard shape.

    partial_completion = mean root score over all answers
    success_rate       = fraction of answers with root score 1.0
    pass3              = fraction of tasks with at least one perfect answer

    This is a conversation-judged dev subset — NOT the official leaderboard score.
    """
    rows = judgments if judgments is not None else read_judgments()
    if not rows:
        return {"judgments": 0, "tasks": 0, "partial_completion": None, "success_rate": None, "pass3": None}
    scores = [float(row.get("score", 0.0)) for row in rows]
    by_task: dict[str, list[float]] = {}
    for row in rows:
        by_task.setdefault(str(row.get("task_id")), []).append(float(row.get("score", 0.0)))
    return {
        "judgments": len(rows),
        "tasks": len(by_task),
        "partial_completion": round(sum(scores) / len(scores), 4),
        "success_rate": round(sum(1 for s in scores if s >= 1.0) / len(scores), 4),
        "pass3": round(sum(1 for v in by_task.values() if max(v) >= 1.0) / len(by_task), 4),
        "per_task": {
            task: {
                "answers": len(values),
                "mean": round(sum(values) / len(values), 4),
                "max": max(values),
            }
            for task, values in by_task.items()
        },
        "official_leaderboard": False,
    }
