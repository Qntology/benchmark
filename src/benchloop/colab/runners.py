"""Shard planning and official-scorer execution for the Colab track.

Agent rollout (browser/deep-research) is intentionally separate.  These
helpers take already-produced answers/trajectories and run the *official*
scorer for a shard, recording per-task evidence and resumable state.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from ..scorer import render_scorer_command, run_official_scorer, scorer_entry
from ..tasks import load_catalog
from .checkpoint import RunStore


def _redact(argv: list[str]) -> list[str]:
    redacted = list(argv)
    for index, part in enumerate(redacted[:-1]):
        if part == "--api_key":
            redacted[index + 1] = "<redacted>"
    return redacted


def task_ids_for_suite(suite: str) -> list[str]:
    if suite == "mind2web2":
        # Public dev only.  Official private ids must be supplied from the
        # gated dataset at run time; they are not invented here.
        return [task["id"] for task in load_catalog("mind2web2").get("tasks", [])]
    if suite == "online-mind2web":
        return [task["id"] for task in load_catalog("online-mind2web").get("tasks", [])]
    raise ValueError(f"unsupported Colab suite: {suite}")


def load_task_ids(path: Path | str) -> list[str]:
    """Load task ids from JSON (list or {tasks:[...]}), JSONL, or text lines."""
    source = Path(path)
    text = source.read_text(encoding="utf-8")
    if source.suffix == ".jsonl":
        ids = []
        for line in text.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            ids.append(str(row.get("task_id") or row.get("id") or row))
        return ids
    if source.suffix == ".json":
        data = json.loads(text)
        if isinstance(data, list):
            return [str(item.get("task_id") or item.get("id") or item) for item in data]
        if isinstance(data, dict):
            rows = data.get("tasks") or data.get("task_ids") or []
            return [str(item.get("task_id") or item.get("id") or item) for item in rows]
        raise ValueError(f"unsupported task id JSON: {source}")
    return [line.strip() for line in text.splitlines() if line.strip()]


def artifact_status(
    suite: str,
    task_id: str,
    *,
    artifacts_root: Path | str,
    agent_name: str,
    answers_per_task: int = 1,
) -> dict[str, Any]:
    root = Path(artifacts_root)
    if suite == "mind2web2":
        expected = [
            root / "answers" / agent_name / task_id / f"answer_{index}.md"
            for index in range(1, answers_per_task + 1)
        ]
    elif suite == "online-mind2web":
        expected = [root / "trajectories" / task_id / "result.json"]
    else:
        raise ValueError(f"unsupported Colab suite: {suite}")
    missing = [str(path) for path in expected if not path.is_file()]
    return {
        "ready": not missing,
        "expected": [str(path) for path in expected],
        "missing": missing,
    }


def plan_scorer_shard(
    store: RunStore,
    *,
    suite: str,
    task_ids: Iterable[str],
    artifacts_root: Path | str,
    agent_name: str,
    answers_per_task: int = 1,
    shard_size: int = 10,
) -> list[dict[str, Any]]:
    """Build a redacted scorer plan for the next unfinished tasks."""
    selected = store.next_shard(task_ids, shard_size=shard_size)
    plan = []
    for task_id in selected:
        artifacts = artifact_status(
            suite,
            task_id,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            answers_per_task=answers_per_task,
        )
        try:
            command = render_scorer_command(
                suite,
                agent_name=agent_name,
                task_id=task_id,
                context={"api_key": "<redacted>"},
            )
            command = _redact(command)
            command_error = None
        except (KeyError, ValueError) as exc:
            command = []
            command_error = str(exc)
        plan.append(
            {
                "task_id": task_id,
                "artifacts": artifacts,
                "command": command,
                "command_error": command_error,
            }
        )
    return plan


def run_scorer_shard(
    store: RunStore,
    *,
    suite: str,
    task_ids: Iterable[str],
    artifacts_root: Path | str,
    agent_name: str,
    answers_per_task: int = 1,
    shard_size: int = 10,
    execute: bool = False,
    env: dict[str, str] | None = None,
    timeout_s: float = 1800.0,
) -> dict[str, Any]:
    """Plan or execute official scorer calls for one shard.

    ``execute=False`` is the safe default and performs no network/API calls.
    """
    plan = plan_scorer_shard(
        store,
        suite=suite,
        task_ids=task_ids,
        artifacts_root=artifacts_root,
        agent_name=agent_name,
        answers_per_task=answers_per_task,
        shard_size=shard_size,
    )
    if not execute:
        return {"executed": False, "plan": plan}

    entry = scorer_entry(suite)
    results = []
    for item in plan:
        task_id = item["task_id"]
        if not item["artifacts"]["ready"]:
            store.append_task(
                {
                    "task_id": task_id,
                    "status": "blocked",
                    "error": "missing artifacts",
                    "artifacts": item["artifacts"]["missing"],
                }
            )
            results.append({"task_id": task_id, "status": "blocked"})
            continue
        if item["command_error"]:
            store.append_task(
                {
                    "task_id": task_id,
                    "status": "error",
                    "error": item["command_error"],
                }
            )
            results.append({"task_id": task_id, "status": "error"})
            continue
        output = run_official_scorer(
            suite,
            agent_name=agent_name,
            task_id=task_id,
            cwd=entry.get("cwd"),
            env=env,
            timeout=timeout_s,
        )
        output["argv"] = _redact(list(output.get("argv") or []))
        scorer_dir = store.root / "scorer"
        scorer_dir.mkdir(parents=True, exist_ok=True)
        output_path = scorer_dir / f"{task_id}.json"
        output_path.write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        status = "scored" if output.get("ok") else "error"
        store.append_task(
            {
                "task_id": task_id,
                "status": status,
                "error": None if output.get("ok") else output.get("stderr", "")[-1000:],
                "artifacts": [str(output_path)],
                "scorer_returncode": output.get("returncode"),
            }
        )
        results.append({"task_id": task_id, "status": status, "output": str(output_path)})
    store.write_resume_token(task_ids, shard_size=shard_size)
    return {"executed": True, "results": results}