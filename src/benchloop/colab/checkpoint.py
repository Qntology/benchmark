"""Run manifests, per-task ledgers and resumable shards for the Colab track."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

TERMINAL_STATUSES = {"passed", "failed", "blocked", "unscored_env_error", "scored"}
ALL_STATUSES = TERMINAL_STATUSES | {"error", "running"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fsync_directory(path: Path) -> bool:
    """Best-effort directory fsync (not supported on Windows)."""
    try:
        descriptor = os.open(str(path), os.O_RDONLY)
    except OSError:
        return False
    try:
        os.fsync(descriptor)
        return True
    except OSError:
        return False
    finally:
        try:
            os.close(descriptor)
        except OSError:
            pass


def _fsync_file(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            os.fsync(handle.fileno())
        return True
    except OSError:
        return False


def _put_in_place(temporary: Path, destination: Path) -> None:
    """``os.replace``. Windows refuses it for a moment while a virus scanner or the search index reads the file that is replaced."""
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            return os.replace(temporary, destination)
        except PermissionError:
            time.sleep(pause)
    os.replace(temporary, destination)


def atomic_write_json(path: Path | str, data: dict[str, Any]) -> None:
    """Write JSON durably: temp file -> fsync -> os.replace -> dir fsync."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    _put_in_place(temporary, destination)
    _fsync_directory(destination.parent)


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
            handle.flush()
            os.fsync(handle.fileno())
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


def local_run_path(work_root: Path | str, run_id: str) -> Path:
    """Container-local execution directory: ``/content/work/<run_id>``."""
    return Path(work_root) / run_id


def drive_run_path(drive_root: Path | str, run_id: str) -> Path:
    """Google Drive checkpoint directory for a run."""
    return Path(drive_root) / run_id


def _copy_tree_durable(source: Path, destination: Path, *, fsync: bool = True) -> dict[str, Any]:
    destination.mkdir(parents=True, exist_ok=True)
    file_count = 0
    total_bytes = 0
    for item in sorted(source.rglob("*")):
        relative = item.relative_to(source)
        target = destination / relative
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        size = target.stat().st_size
        file_count += 1
        total_bytes += size
        if fsync:
            _fsync_file(target)
    if fsync:
        for directory in sorted(
            [destination, *(p for p in destination.rglob("*") if p.is_dir())],
            key=lambda p: len(p.parts),
            reverse=True,
        ):
            _fsync_directory(directory)
    return {"files": file_count, "bytes": total_bytes, "fsynced": bool(fsync)}


def promote_checkpoint(
    source_dir: Path | str,
    destination_dir: Path | str,
    *,
    run_id: str | None = None,
    fsync: bool = True,
) -> dict[str, Any]:
    """Promote a container-local checkpoint to Drive atomically and durably.

    Sequence: copy ``source_dir`` to ``<destination>.part`` -> fsync every file
    and directory -> ``os.replace(part, destination)``.  An existing
    destination is moved aside to ``<destination>.prev`` first and restored if
    the final replace fails, so a partial copy is never exposed as the
    checkpoint.  No ``.part`` directory is left behind on success.
    """
    source = Path(source_dir)
    destination = Path(destination_dir)
    if not source.is_dir():
        raise ValueError(f"checkpoint source directory not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + ".part")
    backup = destination.with_name(destination.name + ".prev")
    if part.exists():
        if part.is_dir():
            shutil.rmtree(part)
        else:
            part.unlink()
    if backup.exists():
        if backup.is_dir():
            shutil.rmtree(backup)
        else:
            backup.unlink()
    copied = _copy_tree_durable(source, part, fsync=fsync)
    moved_backup = False
    try:
        if destination.exists():
            os.replace(destination, backup)
            moved_backup = True
        os.replace(part, destination)
    except Exception:
        if moved_backup and backup.exists() and not destination.exists():
            os.replace(backup, destination)
        raise
    finally:
        if part.exists():
            if part.is_dir():
                shutil.rmtree(part, ignore_errors=True)
            else:
                try:
                    part.unlink()
                except OSError:
                    pass
    if moved_backup and backup.exists():
        if backup.is_dir():
            shutil.rmtree(backup, ignore_errors=True)
        else:
            try:
                backup.unlink()
            except OSError:
                pass
    if fsync:
        _fsync_directory(destination.parent)
    return {
        "promoted": True,
        "run_id": run_id or destination.name,
        "source": str(source),
        "destination": str(destination),
        "part": str(part),
        "files": copied["files"],
        "bytes": copied["bytes"],
        "fsynced": copied["fsynced"],
    }


def promote_run_checkpoint(
    work_root: Path | str,
    drive_root: Path | str,
    run_id: str,
    *,
    fsync: bool = True,
) -> dict[str, Any]:
    """Promote ``<work_root>/<run_id>`` to ``<drive_root>/<run_id>``."""
    return promote_checkpoint(
        local_run_path(work_root, run_id),
        drive_run_path(drive_root, run_id),
        run_id=run_id,
        fsync=fsync,
    )


def _zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(filename=name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def _resolve_task_folders(
    task_folders: Iterable[Path | str] | Path | str,
) -> list[Path]:
    if isinstance(task_folders, (str, Path)):
        candidate = Path(task_folders)
        if candidate.is_dir() and (candidate / "result.json").is_file():
            return [candidate]
        if candidate.is_dir():
            nested = sorted(
                path
                for path in candidate.iterdir()
                if path.is_dir() and (path / "result.json").is_file()
            )
            if nested:
                return nested
        return [candidate]
    return [Path(folder) for folder in task_folders]


def package_submission_zip(
    task_folders: Iterable[Path | str] | Path | str,
    output_path: Path | str,
    *,
    expected_reference_lengths: dict[str, int] | None = None,
    require_valid: bool = True,
) -> dict[str, Any]:
    """Package verified Online-Mind2Web v2 task folders into ``submission.zip``.

    Every folder must contain ``result.json`` and a ``trajectory/`` directory
    that passes the strict v2 prevalidator.  Invalid folders fail closed and
    no zip is promoted.  Entries are deterministic (sorted, fixed timestamp)
    and written through ``.part`` -> fsync -> ``os.replace``.
    """
    from .online_schema import validate_online_mind2web_artifact

    folders = _resolve_task_folders(task_folders)
    if not folders:
        raise ValueError("no task folders supplied for submission.zip")
    expected = expected_reference_lengths or {}
    errors: list[str] = []
    validated: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for folder in folders:
        result_path = folder / "result.json"
        if not result_path.is_file():
            errors.append(f"{folder}: result.json not found")
            continue
        task_id = folder.name
        report = validate_online_mind2web_artifact(
            task_id,
            result_path,
            expected_reference_length=expected.get(task_id),
        )
        if not report.get("valid"):
            errors.append(
                f"{folder}: " + "; ".join(report.get("errors") or ["invalid artifact"])
            )
            continue
        if task_id in seen:
            errors.append(f"{folder}: duplicate task_id {task_id!r}")
            continue
        seen.add(task_id)
        validated.append((task_id, folder))
    if errors and require_valid:
        raise ValueError("submission validation failed: " + " | ".join(errors))
    if not validated:
        raise ValueError("no verified task folders to package")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    part = output.with_name(output.name + ".part")
    if part.exists():
        part.unlink()
    entries = 0
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for task_id, folder in sorted(validated, key=lambda item: item[0]):
            result_path = folder / "result.json"
            data = result_path.read_bytes()
            archive.writestr(_zip_info(f"{task_id}/result.json"), data)
            entries += 1
            trajectory = folder / "trajectory"
            if trajectory.is_dir():
                for item in sorted(trajectory.rglob("*")):
                    if not item.is_file():
                        continue
                    relative = item.relative_to(trajectory).as_posix()
                    archive.writestr(
                        _zip_info(f"{task_id}/trajectory/{relative}"),
                        item.read_bytes(),
                    )
                    entries += 1
    _fsync_file(part)
    os.replace(part, output)
    _fsync_directory(output.parent)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    return {
        "packaged": True,
        "output": str(output),
        "task_ids": sorted(task_id for task_id, _ in validated),
        "entries": entries,
        "sha256": digest,
        "verified": True,
    }


def package_verified_submission(
    run_dir: Path | str,
    *,
    output_path: Path | str | None = None,
    task_ids: Iterable[str] | None = None,
    expected_reference_lengths: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Package ``<run_dir>/trajectories/<task_id>`` folders into submission.zip."""
    root = Path(run_dir)
    trajectories = root / "trajectories"
    if task_ids is None:
        if not trajectories.is_dir():
            raise ValueError(f"trajectories directory not found: {trajectories}")
        folders = sorted(
            path
            for path in trajectories.iterdir()
            if path.is_dir() and (path / "result.json").is_file()
        )
    else:
        folders = [trajectories / str(task_id) for task_id in task_ids]
    destination = Path(output_path) if output_path is not None else root / "submission.zip"
    return package_submission_zip(
        folders,
        destination,
        expected_reference_lengths=expected_reference_lengths,
    )