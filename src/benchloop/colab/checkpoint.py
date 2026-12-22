"""Run manifests, per-task ledgers and resumable shards for the Colab track."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

TERMINAL_STATUSES = {"passed", "failed", "blocked", "unscored_env_error", "scored"}
ALL_STATUSES = TERMINAL_STATUSES | {"error", "running"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path: Path | str, data: dict[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(temporary, destination)


class RunStore:
    """A single resumable run rooted at a Drive-backed directory."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    @property
    def manifest_path(self) -> Path:
        return self.root / "run_manifest.json"

    @property
    def tasks_path(self) -> Path:
        return self.root / "tasks.jsonl"

    @property
    def resume_path(self) -> Path:
        return self.root / "resume_token.json"

    def create_run(
        self,
        *,
        run_id: str,
        suite: str,
        track: str,
        code: dict[str, Any],
        dataset: dict[str, Any],
        runtime: dict[str, Any],
        agent: dict[str, Any],
        judge: dict[str, Any],
    ) -> dict[str, Any]:
        manifest = {
            "schema": "colab_benchmark_run_v1",
            "run_id": run_id,
            "suite": suite,
            "track": track,
            "created_at": _now(),
            "code": code,
            "dataset": dataset,
            "runtime": runtime,
            "agent": agent,
            "judge": judge,
            "official_score": None,
            "official_leaderboard": False,
            "status": "running",
        }
        atomic_write_json(self.manifest_path, manifest)
        return manifest

    def load_manifest(self) -> dict[str, Any]:
        return json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def update_manifest(self, **fields: Any) -> dict[str, Any]:
        manifest = self.load_manifest()
        protected = {"official_score", "official_leaderboard", "official_score_evidence"}
        manifest.update(
            {key: value for key, value in fields.items() if key not in protected}
        )
        manifest["updated_at"] = _now()
        atomic_write_json(self.manifest_path, manifest)
        return manifest

    def append_task(self, record: dict[str, Any]) -> dict[str, Any]:
        task_id = record.get("task_id")
        status = record.get("status")
        if not task_id:
            raise ValueError("task record requires task_id")
        if status not in ALL_STATUSES:
            raise ValueError(f"invalid task status: {status!r}")
        payload = {
            "task_id": str(task_id),
            "attempt": int(record.get("attempt", 1)),
            "status": status,
            "started_at": record.get("started_at"),
            "ended_at": record.get("ended_at") or _now(),
            "code_commit": record.get("code_commit"),
            "dataset_revision": record.get("dataset_revision"),
            "artifacts": list(record.get("artifacts") or []),
            "error": record.get("error"),
        }
        for key, value in record.items():
            if key not in payload:
                payload[key] = value
        self.tasks_path.parent.mkdir(parents=True, exist_ok=True)
        with self.tasks_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
        return payload

    def read_tasks(self) -> list[dict[str, Any]]:
        if not self.tasks_path.exists():
            return []
        return [
            json.loads(line)
            for line in self.tasks_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def latest_by_task(self) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for row in self.read_tasks():
            latest[str(row["task_id"])] = row
        return latest

    def next_shard(
        self,
        task_ids: Iterable[str],
        *,
        shard_size: int = 10,
        max_attempts: int = 2,
    ) -> list[str]:
        """Return the next unfinished task ids, preserving caller order."""
        if shard_size <= 0:
            return []
        latest = self.latest_by_task()
        selected: list[str] = []
        seen: set[str] = set()
        for task_id in task_ids:
            task_id = str(task_id)
            if task_id in seen:
                continue
            seen.add(task_id)
            row = latest.get(task_id)
            if row is None:
                selected.append(task_id)
            elif row.get("status") in TERMINAL_STATUSES:
                continue
            elif row.get("status") == "error" and int(row.get("attempt", 1)) >= max_attempts:
                continue
            else:
                # interrupted "running" or retryable error
                selected.append(task_id)
            if len(selected) >= shard_size:
                break
        return selected

    def write_resume_token(
        self,
        task_ids: Iterable[str],
        *,
        shard_size: int = 10,
        max_attempts: int = 2,
    ) -> dict[str, Any]:
        ordered = [str(task_id) for task_id in task_ids]
        latest = self.latest_by_task()
        terminal = sum(
            1 for task_id in ordered if latest.get(task_id, {}).get("status") in TERMINAL_STATUSES
        )
        token = {
            "run_id": self.load_manifest().get("run_id"),
            "suite": self.load_manifest().get("suite"),
            "created_at": _now(),
            "next_task_ids": self.next_shard(
                ordered, shard_size=shard_size, max_attempts=max_attempts
            ),
            "terminal_count": terminal,
            "total_tasks": len(ordered),
            "remaining_count": len(ordered) - terminal,
            "shard_size": shard_size,
            "max_attempts": max_attempts,
        }
        atomic_write_json(self.resume_path, token)
        return token

    def record_official_score(
        self,
        score: float,
        *,
        evidence_path: Path | str,
    ) -> dict[str, Any]:
        """Record a score only when the official scorer output file exists."""
        evidence = Path(evidence_path)
        if not evidence.is_file():
            raise ValueError(f"official scorer evidence not found: {evidence}")
        manifest = self.load_manifest()
        manifest["official_score"] = float(score)
        manifest["official_score_evidence"] = str(evidence)
        manifest["official_leaderboard"] = True
        manifest["status"] = "completed"
        manifest["completed_at"] = _now()
        atomic_write_json(self.manifest_path, manifest)
        return manifest

    def finish(self, status: str = "completed") -> dict[str, Any]:
        return self.update_manifest(status=status, completed_at=_now())