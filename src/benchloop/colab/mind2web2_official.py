"""Mind2Web 2 official coverage, answer, summary and score-recording gates.

This module is intentionally dependency-free (stdlib only).  It never invents
private task ids, never calls an LLM or network endpoint, and never marks a run
official until a full official summary for the validated 120/130 task manifest
has been parsed, hashed and recorded against a clean, pinned checkout.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ..manifest import REPO_ROOT
from ..upstream_guard import RETIRED_JUDGES, eval_reference_date
from .bootstrap import git_worktree_status, suite_pin
from .checkpoint import RunStore, atomic_write_json

MIND2WEB2_OFFICIAL_MANIFEST_SCHEMA = "mind2web2_official_manifest_v1"
MIND2WEB2_SHARD_PLAN_SCHEMA = "mind2web2_official_shard_plan_v1"
MIND2WEB2_ANSWER_VALIDATION_SCHEMA = "mind2web2_answer_validation_v1"
MIND2WEB2_SUMMARY_EVIDENCE_SCHEMA = "mind2web2_official_score_evidence_v1"
MIND2WEB2_EVAL_VERSION = "2025_10_23"
MIND2WEB2_PRIVATE_TASK_COUNT = 120
MIND2WEB2_FULL_TASK_COUNT = 130
MIND2WEB2_SHARD_COUNT = 7
MIND2WEB2_MAX_SHARD_SIZE = 20
MIND2WEB2_ANSWERS_PER_TASK = 3
MIND2WEB2_ANSWER_FILES = ("answer_1.md", "answer_2.md", "answer_3.md")

_COVERAGE_ALIASES = {
    "private": ("private_120", MIND2WEB2_PRIVATE_TASK_COUNT),
    "private_120": ("private_120", MIND2WEB2_PRIVATE_TASK_COUNT),
    "private-120": ("private_120", MIND2WEB2_PRIVATE_TASK_COUNT),
    "private_test": ("private_120", MIND2WEB2_PRIVATE_TASK_COUNT),
    "test": ("private_120", MIND2WEB2_PRIVATE_TASK_COUNT),
    "full": ("full_130", MIND2WEB2_FULL_TASK_COUNT),
    "full_130": ("full_130", MIND2WEB2_FULL_TASK_COUNT),
    "full-130": ("full_130", MIND2WEB2_FULL_TASK_COUNT),
    "full_official": ("full_130", MIND2WEB2_FULL_TASK_COUNT),
    "official": ("full_130", MIND2WEB2_FULL_TASK_COUNT),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _extract_item_task_id(item: Any) -> str:
    if isinstance(item, dict):
        value = item.get("task_id") or item.get("id") or item.get("name")
        if value is None:
            raise ValueError(f"task manifest item missing task_id/id: {item!r}")
        return str(value)
    return str(item)


def normalize_task_ids(
    raw_task_ids: Iterable[Any],
    *,
    coverage: str | None = None,
    source: str = "<memory>",
) -> dict[str, Any]:
    """Validate official Mind2Web 2 task ids (120 private or 130 full)."""
    ids: list[str] = []
    seen: set[str] = set()
    duplicates: list[str] = []
    for item in raw_task_ids:
        task_id = _extract_item_task_id(item)
        if not task_id or task_id != task_id.strip():
            raise ValueError(f"invalid empty/whitespace task id in {source}: {task_id!r}")
        if (
            "/" in task_id
            or "\\" in task_id
            or "\x00" in task_id
            or task_id in {".", ".."}
            or ".." in task_id
        ):
            raise ValueError(f"unsafe task id in {source}: {task_id!r}")
        if task_id in seen:
            duplicates.append(task_id)
            continue
        seen.add(task_id)
        ids.append(task_id)
    if duplicates:
        raise ValueError(
            "duplicate task ids in " + source + ": " + ", ".join(sorted(set(duplicates)))
        )
    if not ids:
        raise ValueError(f"empty task id manifest: {source}")
    if coverage in (None, "auto"):
        if len(ids) == MIND2WEB2_PRIVATE_TASK_COUNT:
            label = "private_120"
        elif len(ids) == MIND2WEB2_FULL_TASK_COUNT:
            label = "full_130"
        else:
            raise ValueError(
                f"official Mind2Web 2 requires {MIND2WEB2_PRIVATE_TASK_COUNT} private "
                f"or {MIND2WEB2_FULL_TASK_COUNT} full task ids; got {len(ids)} in {source}"
            )
    else:
        alias = _COVERAGE_ALIASES.get(str(coverage))
        if alias is None:
            raise ValueError(f"unknown Mind2Web 2 coverage: {coverage!r}")
        label, expected = alias
        if len(ids) != expected:
            raise ValueError(
                f"coverage {label} requires exactly {expected} unique task ids; "
                f"got {len(ids)} in {source}"
            )
    return {
        "coverage": label,
        "task_count": len(ids),
        "task_ids": ids,
        "source": source,
    }


def _parse_task_manifest_file(path: Path) -> list[Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        rows: list[Any] = []
        for line in text.splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows
    if path.suffix == ".json":
        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("task_ids", "tasks", "private_task_ids", "full_task_ids"):
                value = data.get(key)
                if isinstance(value, list):
                    return value
                if isinstance(value, dict):
                    return list(value.keys())
            raise ValueError(f"task manifest JSON missing task_ids/tasks list: {path}")
        raise ValueError(f"unsupported task manifest JSON: {path}")
    return [line.strip() for line in text.splitlines() if line.strip()]


def build_shard_plan(
    task_ids: Iterable[str],
    *,
    coverage: str | None = None,
    shard_count: int = MIND2WEB2_SHARD_COUNT,
    max_shard_size: int = MIND2WEB2_MAX_SHARD_SIZE,
    source: str = "<memory>",
) -> dict[str, Any]:
    """Split official ids deterministically into 7 non-empty shards (max 20)."""
    info = normalize_task_ids(task_ids, coverage=coverage, source=source)
    ids = list(info["task_ids"])
    if shard_count != MIND2WEB2_SHARD_COUNT:
        raise ValueError(f"Mind2Web 2 official plan requires {MIND2WEB2_SHARD_COUNT} shards")
    if len(ids) > shard_count * max_shard_size:
        raise ValueError(
            f"{len(ids)} tasks exceed {shard_count} shards x {max_shard_size} tasks"
        )
    if len(ids) < shard_count:
        raise ValueError(f"{len(ids)} tasks cannot fill {shard_count} non-empty shards")
    base, remainder = divmod(len(ids), shard_count)
    shards: list[dict[str, Any]] = []
    cursor = 0
    for index in range(shard_count):
        size = base + (1 if index < remainder else 0)
        chunk = ids[cursor : cursor + size]
        cursor += size
        shards.append(
            {
                "shard_index": index,
                "shard_number": index + 1,
                "shard_id": f"shard-{index + 1:02d}",
                "task_count": len(chunk),
                "task_ids": chunk,
            }
        )
    return {
        "schema": MIND2WEB2_SHARD_PLAN_SCHEMA,
        "suite": "mind2web2",
        "coverage": info["coverage"],
        "task_count": len(ids),
        "shard_count": shard_count,
        "max_shard_size": max_shard_size,
        "split_policy": "even deterministic split, max 20 tasks per shard",
        "shards": shards,
    }


def validate_shard_plan(
    shard_plan: dict[str, Any] | list[dict[str, Any]],
    task_ids: Iterable[str],
    *,
    shard_count: int = MIND2WEB2_SHARD_COUNT,
    max_shard_size: int = MIND2WEB2_MAX_SHARD_SIZE,
) -> list[str]:
    errors: list[str] = []
    shards = shard_plan.get("shards") if isinstance(shard_plan, dict) else shard_plan
    if not isinstance(shards, list):
        return ["shard plan missing shards list"]
    if len(shards) != shard_count:
        errors.append(f"expected {shard_count} shards, got {len(shards)}")
    expected = [str(task_id) for task_id in task_ids]
    expected_set = set(expected)
    if len(expected_set) != len(expected):
        errors.append("expected task_ids contain duplicates")
    flattened: list[str] = []
    for index, shard in enumerate(shards):
        if not isinstance(shard, dict):
            errors.append(f"shard {index} is not an object")
            continue
        rows = shard.get("task_ids")
        if not isinstance(rows, list):
            errors.append(f"shard {index} missing task_ids list")
            continue
        if not rows:
            errors.append(f"shard {index} is empty")
        if len(rows) > max_shard_size:
            errors.append(
                f"shard {index} has {len(rows)} tasks (max {max_shard_size})"
            )
        for row in rows:
            flattened.append(str(row))
    if len(flattened) != len(set(flattened)):
        errors.append("shard plan contains duplicate task ids")
    if set(flattened) != expected_set:
        missing = sorted(expected_set - set(flattened))
        extra = sorted(set(flattened) - expected_set)
        if missing:
            errors.append(f"shard plan missing tasks: {', '.join(missing[:10])}")
        if extra:
            errors.append(f"shard plan has unexpected tasks: {', '.join(extra[:10])}")
    return errors


def load_official_task_manifest(
    path: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"official Mind2Web 2 task manifest not found: {source}")
    raw = _parse_task_manifest_file(source)
    info = normalize_task_ids(raw, coverage=coverage, source=str(source))
    shard_plan = build_shard_plan(
        info["task_ids"], coverage=info["coverage"], source=str(source)
    )
    return {
        "schema": MIND2WEB2_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "mind2web2",
        "official": True,
        "scope": info["coverage"],
        "coverage": info["coverage"],
        "task_count": info["task_count"],
        "task_ids": info["task_ids"],
        "source": str(source),
        "source_sha256": sha256_file(source),
        "shard_plan": shard_plan,
    }


def prepare_official_task_manifest(
    source_path: Path | str,
    run_dir: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    """Validate a supplied official manifest and write task_ids/shard_plan."""
    manifest = load_official_task_manifest(source_path, coverage=coverage)
    root = Path(run_dir)
    task_ids_document = {
        "schema": MIND2WEB2_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "mind2web2",
        "official": True,
        "coverage": manifest["coverage"],
        "scope": manifest["coverage"],
        "task_count": manifest["task_count"],
        "task_ids": manifest["task_ids"],
        "source": manifest["source"],
        "source_sha256": manifest["source_sha256"],
        "prepared_at": _now(),
    }
    atomic_write_json(root / "task_ids.json", task_ids_document)
    atomic_write_json(root / "shard_plan.json", manifest["shard_plan"])
    manifest["task_ids_path"] = str(root / "task_ids.json")
    manifest["shard_plan_path"] = str(root / "shard_plan.json")
    manifest["task_ids_sha256"] = sha256_file(root / "task_ids.json")
    manifest["shard_plan_sha256"] = sha256_file(root / "shard_plan.json")
    return manifest


def load_run_official_task_manifest(
    run_dir: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    root = Path(run_dir)
    task_ids_path = root / "task_ids.json"
    if not task_ids_path.is_file():
        raise ValueError(
            f"official task manifest not prepared: {task_ids_path} is missing; "
            "run prepare_official_task_manifest() with the gated private-120/full-130 ids"
        )
    document = json.loads(task_ids_path.read_text(encoding="utf-8"))
    if isinstance(document, dict) and document.get("official") is False:
        raise ValueError("task_ids.json is marked official=false; public dev ids are not official coverage")
    raw = document.get("task_ids") if isinstance(document, dict) else document
    if not isinstance(raw, list):
        raise ValueError(f"task_ids.json missing task_ids list: {task_ids_path}")
    info = normalize_task_ids(raw, coverage=coverage, source=str(task_ids_path))
    shard_path = root / "shard_plan.json"
    if shard_path.is_file():
        shard_plan = json.loads(shard_path.read_text(encoding="utf-8"))
        errors = validate_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid shard_plan.json: " + "; ".join(errors))
    else:
        shard_plan = build_shard_plan(
            info["task_ids"], coverage=info["coverage"], source=str(task_ids_path)
        )
        errors = validate_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid derived shard plan: " + "; ".join(errors))
    return {
        "schema": MIND2WEB2_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "mind2web2",
        "official": True,
        "scope": info["coverage"],
        "coverage": info["coverage"],
        "task_count": info["task_count"],
        "task_ids": info["task_ids"],
        "source": str(task_ids_path),
        "source_sha256": sha256_file(task_ids_path),
        "shard_plan": shard_plan,
        "shard_plan_path": str(shard_path) if shard_path.is_file() else None,
        "shard_plan_sha256": sha256_file(shard_path) if shard_path.is_file() else None,
    }


def validate_mind2web2_answers(
    answers_root: Path | str,
    agent_name: str,
    task_ids: Iterable[str],
    *,
    answers_per_task: int = MIND2WEB2_ANSWERS_PER_TASK,
    require_nonempty: bool = True,
) -> dict[str, Any]:
    """Validate ``<answers_root>/<agent>/<task>/answer_1..N.md`` coverage."""
    root = Path(answers_root) / agent_name
    ids = [str(task_id) for task_id in task_ids]
    if not ids:
        raise ValueError("answer validation requires at least one task id")
    if len(set(ids)) != len(ids):
        raise ValueError("answer validation task ids contain duplicates")
    if answers_per_task < 1:
        raise ValueError("answers_per_task must be >= 1")
    missing: list[str] = []
    empty: list[str] = []
    errors: list[str] = []
    tasks: dict[str, dict[str, Any]] = {}
    for task_id in ids:
        task_rows: list[dict[str, Any]] = []
        task_valid = True
        for index in range(1, answers_per_task + 1):
            path = root / task_id / f"answer_{index}.md"
            exists = path.is_file()
            non_empty = False
            digest = None
            size = None
            if not exists:
                missing.append(str(path))
                task_valid = False
            else:
                try:
                    data = path.read_bytes()
                    size = len(data)
                    digest = hashlib.sha256(data).hexdigest()
                    non_empty = bool(data.strip())
                    if require_nonempty and not non_empty:
                        empty.append(str(path))
                        task_valid = False
                except OSError as exc:
                    errors.append(f"{path}: read error: {exc}")
                    task_valid = False
            task_rows.append(
                {
                    "index": index,
                    "file": f"answer_{index}.md",
                    "path": str(path),
                    "exists": exists,
                    "non_empty": non_empty,
                    "bytes": size,
                    "sha256": digest,
                }
            )
        tasks[task_id] = {"valid": task_valid, "answers": task_rows}
    ok = bool(ids and not missing and not empty and not errors and all(
        row["valid"] for row in tasks.values()
    ))
    return {
        "schema": MIND2WEB2_ANSWER_VALIDATION_SCHEMA,
        "ok": ok,
        "answers_root": str(Path(answers_root)),
        "agent_name": agent_name,
        "task_count": len(ids),
        "answers_per_task": answers_per_task,
        "expected_answers": len(ids) * answers_per_task,
        "missing": missing,
        "empty": empty,
        "errors": errors,
        "tasks": tasks,
    }


def _finite_metric(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"summary metric {name} must be numeric, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"summary metric {name} must be finite, got {value!r}")
    if not 0.0 <= number <= 1.0:
        raise ValueError(f"summary metric {name} must be in [0, 1], got {value!r}")
    return number


def parse_mind2web2_official_summary(
    summary_path: Path | str,
    *,
    expected_task_ids: Iterable[str],
    agent_name: str | None = None,
    expected_num_runs: int = MIND2WEB2_ANSWERS_PER_TASK,
) -> dict[str, Any]:
    """Parse and strictly validate ``<eval_results_root>/<agent>/summary.json``.

    Upstream format (``mind2web2/eval_runner.py::generate_result_summary``):
    ``avg_score``, ``success_rate``, ``pass_at_{num_runs}`` (``pass_at_3`` for
    the required 3 answers/task), ``num_tasks``, ``num_runs``, ``tasks``.
    Subsets, missing metrics, missing answers, or non-3 runs fail closed.
    """
    path = Path(summary_path)
    if not path.is_file():
        raise ValueError(f"official Mind2Web 2 summary not found: {path}")
    expected = normalize_task_ids(expected_task_ids, source="expected_task_ids")
    expected_ids = expected["task_ids"]
    expected_set = set(expected_ids)
    if expected_num_runs != MIND2WEB2_ANSWERS_PER_TASK:
        raise ValueError("official Mind2Web 2 requires exactly 3 answers/runs per task")
    try:
        summary = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid official summary JSON {path}: {exc}") from exc
    if not isinstance(summary, dict):
        raise ValueError(f"official summary must be a JSON object: {path}")
    errors: list[str] = []
    if agent_name is not None and summary.get("agent_name") not in (None, agent_name):
        errors.append(
            f"summary agent_name {summary.get('agent_name')!r} != expected {agent_name!r}"
        )
    num_tasks = summary.get("num_tasks")
    if num_tasks != len(expected_ids):
        errors.append(
            f"summary num_tasks {num_tasks!r} != expected {len(expected_ids)}"
        )
    num_runs = summary.get("num_runs")
    if num_runs != expected_num_runs:
        errors.append(
            f"summary num_runs {num_runs!r} != expected {expected_num_runs}"
        )
    pass_key = f"pass_at_{expected_num_runs}"
    metrics: dict[str, float] = {}
    for key in ("avg_score", "success_rate", pass_key):
        try:
            metrics[key] = _finite_metric(summary.get(key), key)
        except ValueError as exc:
            errors.append(str(exc))
    if "pass_at_3" not in summary and pass_key == "pass_at_3":
        errors.append("summary missing required metric pass_at_3")
    tasks = summary.get("tasks")
    if not isinstance(tasks, dict):
        errors.append("summary missing tasks coverage object")
        tasks = {}
    actual_set = set(str(key) for key in tasks.keys())
    missing_tasks = sorted(expected_set - actual_set)
    extra_tasks = sorted(actual_set - expected_set)
    if missing_tasks:
        errors.append(
            f"summary missing {len(missing_tasks)} expected tasks: "
            + ", ".join(missing_tasks[:10])
        )
    if extra_tasks:
        errors.append(
            f"summary contains {len(extra_tasks)} unexpected tasks: "
            + ", ".join(extra_tasks[:10])
        )
    required_answer_names = {f"answer_{index}.md" for index in range(1, expected_num_runs + 1)}
    for task_id in expected_ids:
        entry = tasks.get(task_id)
        if not isinstance(entry, dict):
            continue
        answers = entry.get("answers")
        if not isinstance(answers, list) or len(answers) != expected_num_runs:
            errors.append(
                f"task {task_id}: expected {expected_num_runs} evaluated answers, "
                f"got {len(answers) if isinstance(answers, list) else type(answers).__name__}"
            )
            continue
        names: set[str] = set()
        for answer in answers:
            if not isinstance(answer, dict):
                errors.append(f"task {task_id}: answer entry is not an object")
                continue
            name = str(answer.get("answer_name") or "")
            names.add(name)
            try:
                _finite_metric(answer.get("score"), f"tasks.{task_id}.score")
            except ValueError as exc:
                errors.append(str(exc))
        if names != required_answer_names:
            errors.append(
                f"task {task_id}: answer coverage {sorted(names)} != "
                f"{sorted(required_answer_names)}"
            )
        if "pass" in entry and not isinstance(entry.get("pass"), bool):
            errors.append(f"task {task_id}: pass must be boolean")
    if errors:
        raise ValueError("invalid official Mind2Web 2 summary: " + "; ".join(errors[:20]))
    return {
        "schema": "mind2web2_official_summary_parsed_v1",
        "summary_path": str(path),
        "summary_sha256": sha256_file(path),
        "agent_name": summary.get("agent_name") or agent_name,
        "coverage": expected["coverage"],
        "num_tasks": len(expected_ids),
        "num_runs": expected_num_runs,
        "metrics": metrics,
        "pass_at_key": pass_key,
        "tasks_covered": len(tasks),
        "answers_per_task": expected_num_runs,
        "raw_summary": summary,
    }


def collect_mind2web2_evidence_hashes(
    *,
    summary_path: Path | str,
    eval_results_root: Path | str,
    agent_name: str,
    task_ids: Iterable[str],
    answers_root: Path | str | None = None,
    answers_per_task: int = MIND2WEB2_ANSWERS_PER_TASK,
) -> dict[str, Any]:
    """Hash summary.json, every per-task summary.json and answer files."""
    summary = Path(summary_path)
    results_root = Path(eval_results_root) / agent_name
    ids = [str(task_id) for task_id in task_ids]
    files: dict[str, dict[str, Any]] = {}
    missing: list[str] = []

    def _add(label: str, path: Path) -> None:
        if not path.is_file():
            missing.append(str(path))
            return
        files[label] = {"path": str(path), "bytes": path.stat().st_size, "sha256": sha256_file(path)}

    _add("summary.json", summary)
    for task_id in ids:
        task_summary = results_root / task_id / "summary.json"
        _add(f"tasks/{task_id}/summary.json", task_summary)
        if answers_root is not None:
            for index in range(1, answers_per_task + 1):
                answer_path = Path(answers_root) / agent_name / task_id / f"answer_{index}.md"
                _add(f"answers/{task_id}/answer_{index}.md", answer_path)
    return {"ok": not missing, "files": files, "missing": missing}


def verify_upstream_pin(
    upstream_root: Path | str,
    expected_commit: str,
) -> dict[str, Any]:
    """Verify the upstream checkout HEAD equals the pinned commit and is clean."""
    root = Path(upstream_root)
    report: dict[str, Any] = {
        "root": str(root),
        "expected_commit": expected_commit,
        "head": None,
        "verified": False,
        "clean": False,
        "ok": False,
        "reason": None,
    }
    if not root.exists():
        report["reason"] = f"upstream checkout missing: {root}"
        return report
    status = git_worktree_status(root)
    report["clean"] = bool(status.get("checked") and status.get("clean"))
    report["worktree"] = status
    if not status.get("checked"):
        report["reason"] = f"upstream checkout is not a git worktree: {status.get('reason')}"
        return report
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report["reason"] = f"git rev-parse failed: {exc}"
        return report
    if completed.returncode != 0:
        report["reason"] = f"git rev-parse exited {completed.returncode}"
        return report
    head = completed.stdout.strip()
    report["head"] = head
    report["verified"] = head == expected_commit
    if not report["verified"]:
        report["reason"] = f"upstream HEAD {head} != pinned commit {expected_commit}"
        return report
    if not report["clean"]:
        report["reason"] = "upstream checkout is dirty"
        return report
    report["ok"] = True
    report["reason"] = "upstream checkout pinned and clean"
    return report


def benchmark_repo_state(repo_root: Path | str | None = None) -> dict[str, Any]:
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    status = git_worktree_status(root)
    report: dict[str, Any] = {
        "repo": str(root),
        "checked": bool(status.get("checked")),
        "clean": bool(status.get("checked") and status.get("clean")),
        "head": None,
        "reason": status.get("reason"),
        "porcelain": list(status.get("porcelain") or []),
    }
    if not report["checked"]:
        return report
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report["reason"] = f"git rev-parse failed: {exc}"
        return report
    if completed.returncode == 0:
        report["head"] = completed.stdout.strip()
    else:
        report["reason"] = f"git rev-parse exited {completed.returncode}"
    return report


def _official_manifest_from_store(
    store: RunStore,
    manifest: dict[str, Any],
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    embedded = manifest.get("official_task_manifest")
    if isinstance(embedded, dict) and isinstance(embedded.get("task_ids"), list):
        info = normalize_task_ids(
            embedded["task_ids"],
            coverage=coverage or embedded.get("coverage"),
            source="run_manifest.official_task_manifest",
        )
        shard_plan = embedded.get("shard_plan")
        if not isinstance(shard_plan, dict):
            shard_plan = build_shard_plan(
                info["task_ids"], coverage=info["coverage"], source="run_manifest"
            )
        errors = validate_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid embedded shard plan: " + "; ".join(errors))
        return {
            "schema": MIND2WEB2_OFFICIAL_MANIFEST_SCHEMA,
            "suite": "mind2web2",
            "official": True,
            "scope": info["coverage"],
            "coverage": info["coverage"],
            "task_count": info["task_count"],
            "task_ids": info["task_ids"],
            "source": "run_manifest.official_task_manifest",
            "source_sha256": embedded.get("source_sha256"),
            "shard_plan": shard_plan,
        }
    return load_run_official_task_manifest(store.root, coverage=coverage)


def check_mind2web2_official_prerequisites(
    store: RunStore,
    *,
    task_ids: Iterable[str] | None = None,
    agent_name: str | None = None,
    env: dict[str, str] | None = None,
    upstream_root: Path | str | None = None,
    repo_root: Path | str | None = None,
    require_answers: bool = True,
    require_benchmark_clean: bool = True,
    coverage: str | None = None,
) -> dict[str, Any]:
    """Fail-closed prerequisite report for official Mind2Web 2 scoring."""
    environment = dict(env) if env is not None else dict(os.environ)
    errors: list[str] = []
    checks: dict[str, Any] = {}
    report: dict[str, Any] = {
        "schema": "mind2web2_official_prerequisite_gate_v1",
        "passed": False,
        "ok": False,
        "reason": None,
        "errors": errors,
        "checks": checks,
        "task_ids": [],
        "task_count": 0,
        "coverage": None,
        "agent_name": agent_name,
    }
    manifest: dict[str, Any] | None = None
    if not store.manifest_path.is_file():
        errors.append(f"run manifest missing: {store.manifest_path}")
    else:
        try:
            manifest = store.load_manifest()
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"run manifest unreadable: {exc}")
    if manifest is not None:
        checks["suite"] = manifest.get("suite") == "mind2web2"
        if manifest.get("suite") != "mind2web2":
            errors.append(f"run suite is {manifest.get('suite')!r}, expected 'mind2web2'")
        if manifest.get("track") != "official_candidate":
            errors.append(
                f"run track is {manifest.get('track')!r}, expected 'official_candidate'"
            )
        audit_passed = manifest.get("audit_passed") is True
        checks["audit_passed"] = audit_passed
        if not audit_passed:
            errors.append(
                "bootstrap audit_passed is not true; run bootstrap and resolve audit findings first"
            )
        judge = manifest.get("judge") if isinstance(manifest.get("judge"), dict) else {}
        judge_model = judge.get("model")
        checks["judge_model"] = judge_model
        if not judge_model:
            errors.append("manifest judge.model is missing")
        elif judge_model in RETIRED_JUDGES:
            errors.append(f"manifest judge model {judge_model!r} is retired")
        reference_date = manifest.get("eval_reference_date")
        if not reference_date:
            try:
                reference_date = eval_reference_date("mind2web2", environment).isoformat()
            except Exception as exc:  # pragma: no cover - defensive
                errors.append(f"eval reference date invalid: {exc}")
        checks["eval_reference_date"] = reference_date
        if not reference_date:
            errors.append("eval_reference_date is missing")
        code = manifest.get("code") if isinstance(manifest.get("code"), dict) else {}
        pin = suite_pin("mind2web2")
        manifest_upstream_commit = code.get("upstream_commit")
        checks["upstream_commit_matches_pin"] = manifest_upstream_commit == pin["commit"]
        if manifest_upstream_commit != pin["commit"]:
            errors.append(
                f"manifest upstream_commit {manifest_upstream_commit!r} != pin {pin['commit']}"
            )
        if agent_name is None:
            agent = manifest.get("agent") if isinstance(manifest.get("agent"), dict) else {}
            agent_name = agent.get("name")
        report["agent_name"] = agent_name

    official_manifest: dict[str, Any] | None = None
    if manifest is not None:
        try:
            official_manifest = _official_manifest_from_store(
                store, manifest, coverage=coverage
            )
        except ValueError as exc:
            errors.append(str(exc))
    if official_manifest is not None:
        all_ids = official_manifest["task_ids"]
        checks["coverage"] = official_manifest["coverage"]
        checks["task_count"] = official_manifest["task_count"]
        report["coverage"] = official_manifest["coverage"]
        if task_ids is None:
            selected = list(all_ids)
        else:
            selected = [str(task_id) for task_id in task_ids]
            if not selected:
                errors.append("no task ids selected for scoring")
            if len(set(selected)) != len(selected):
                errors.append("selected task ids contain duplicates")
            unknown = [task_id for task_id in selected if task_id not in set(all_ids)]
            if unknown:
                errors.append(
                    f"selected task ids not in official manifest: {', '.join(unknown[:10])}"
                )
        report["task_ids"] = selected
        report["task_count"] = len(selected)
        shard_errors = validate_shard_plan(
            official_manifest["shard_plan"], all_ids
        )
        checks["shard_plan_valid"] = not shard_errors
        if shard_errors:
            errors.append("invalid 7-shard plan: " + "; ".join(shard_errors))
        if require_answers:
            if not agent_name:
                errors.append("agent_name is required to validate answers")
            else:
                try:
                    answers = validate_mind2web2_answers(
                        store.root / "answers",
                        str(agent_name),
                        selected,
                        answers_per_task=MIND2WEB2_ANSWERS_PER_TASK,
                    )
                    checks["answers"] = {
                        "ok": answers["ok"],
                        "task_count": answers["task_count"],
                        "expected_answers": answers["expected_answers"],
                        "missing": len(answers["missing"]),
                        "empty": len(answers["empty"]),
                    }
                    report["answers"] = answers
                    if not answers["ok"]:
                        if answers["missing"]:
                            errors.append(
                                f"missing {len(answers['missing'])} required answer file(s) "
                                "(3 non-empty answers/task required)"
                            )
                        if answers["empty"]:
                            errors.append(
                                f"empty {len(answers['empty'])} required answer file(s)"
                            )
                        if answers["errors"]:
                            errors.append("answer validation errors: " + "; ".join(answers["errors"][:5]))
                except ValueError as exc:
                    errors.append(str(exc))
        missing_env = [name for name in ("OPENAI_API_KEY",) if not environment.get(name)]
        checks["env_present"] = {"OPENAI_API_KEY": bool(environment.get("OPENAI_API_KEY"))}
        if missing_env:
            errors.append("missing required environment: " + ", ".join(missing_env))
        if upstream_root is None:
            pin_evidence = code.get("upstream_pin_evidence") if manifest else None
            if isinstance(pin_evidence, dict) and pin_evidence.get("checkout"):
                upstream_root = pin_evidence["checkout"]
        if upstream_root is None:
            upstream_root = environment.get("BENCHLOOP_MIND2WEB2_ROOT")
        if upstream_root is None:
            upstream_root = "/content/work/Mind2Web-2" if os.name != "nt" else "C:\\Users\\HP\\bench\\Mind2Web-2"
        pin_report = verify_upstream_pin(upstream_root, pin["commit"])
        checks["upstream_pin"] = {
            "ok": bool(pin_report.get("ok")),
            "verified": bool(pin_report.get("verified")),
            "clean": bool(pin_report.get("clean")),
            "head": pin_report.get("head"),
            "expected_commit": pin["commit"],
            "root": str(upstream_root),
            "reason": pin_report.get("reason"),
        }
        report["upstream_pin"] = pin_report
        if not pin_report.get("ok"):
            errors.append(str(pin_report.get("reason") or "upstream pin verification failed"))
        eval_scripts_root = (
            environment.get("BENCHLOOP_MIND2WEB2_EVAL_SCRIPTS_ROOT")
            or str(Path(upstream_root) / "eval_scripts")
        )
        eval_scripts_ok = Path(eval_scripts_root).is_dir()
        checks["eval_scripts_root"] = {"path": eval_scripts_root, "exists": eval_scripts_ok}
        if not eval_scripts_ok:
            errors.append(f"eval_scripts_root not found: {eval_scripts_root}")
        if require_benchmark_clean:
            repo = benchmark_repo_state(repo_root)
            report["benchmark_repo"] = repo
            checks["benchmark_repo_clean"] = bool(repo.get("clean"))
            if not repo.get("clean"):
                errors.append(
                    "benchmark repo is not a clean git worktree; commit/approve changes "
                    "before official scoring"
                )
            manifest_commit = code.get("benchmark_commit") if manifest else None
            checks["benchmark_commit"] = {
                "manifest": manifest_commit,
                "current": repo.get("head"),
                "matches": bool(
                    manifest_commit
                    and manifest_commit != "unknown"
                    and repo.get("head")
                    and manifest_commit == repo.get("head")
                ),
            }
            if repo.get("clean") and not checks["benchmark_commit"]["matches"]:
                errors.append(
                    f"manifest benchmark_commit {manifest_commit!r} does not match clean "
                    f"HEAD {repo.get('head')!r}"
                )
    report["passed"] = bool(not errors)
    report["ok"] = report["passed"]
    report["reason"] = errors[0] if errors else "official Mind2Web 2 prerequisites verified"
    return report


def _update_official_loop_state(
    store: RunStore,
    *,
    promoted: bool,
    blocked: bool,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifest = store.load_manifest()
    loop = dict(manifest.get("official_loop_r") or {})
    loop.update(
        {
            "tier": "OFFICIAL_LOOP_R",
            "promoted": bool(promoted),
            "blocked": bool(blocked),
            "reason": reason,
        }
    )
    fields: dict[str, Any] = {
        "official_candidate": True,
        "official": bool(promoted),
        "official_loop_r": loop,
        "official_loop_r_blocked": bool(blocked),
    }
    if extra:
        fields.update(extra)
    return store.update_manifest(**fields)


def finalize_mind2web2_official_run(
    store: RunStore,
    *,
    agent_name: str | None = None,
    eval_results_root: Path | str | None = None,
    answers_root: Path | str | None = None,
    env: dict[str, str] | None = None,
    upstream_root: Path | str | None = None,
    repo_root: Path | str | None = None,
    task_ids: Iterable[str] | None = None,
    execute: bool = False,
    coverage: str | None = None,
) -> dict[str, Any]:
    """Validate full official output and only then record the official score.

    ``execute=False`` is a plan/dry-run: validation is reported but neither the
    evidence file nor the manifest official fields are written.
    """
    environment = dict(env) if env is not None else dict(os.environ)
    manifest = store.load_manifest() if store.manifest_path.is_file() else {}
    if manifest.get("suite") != "mind2web2":
        reason = f"run suite is {manifest.get('suite')!r}, expected 'mind2web2'"
        if execute:
            _update_official_loop_state(
                store,
                promoted=False,
                blocked=True,
                reason=reason,
                extra={"official_blocked_reason": reason},
            )
        return {"recorded": False, "official": False, "official_score": None, "blocked": "wrong_suite", "reason": reason}
    if agent_name is None:
        agent = manifest.get("agent") if isinstance(manifest.get("agent"), dict) else {}
        agent_name = agent.get("name")
    gate = check_mind2web2_official_prerequisites(
        store,
        task_ids=None,
        agent_name=agent_name,
        env=environment,
        upstream_root=upstream_root,
        repo_root=repo_root,
        require_answers=True,
        require_benchmark_clean=True,
        coverage=coverage,
    )
    blocked_reason: str | None = None
    parsed: dict[str, Any] | None = None
    evidence_hashes: dict[str, Any] | None = None
    official_manifest: dict[str, Any] | None = None
    expected_ids: list[str] = []
    if not gate.get("passed"):
        blocked_reason = f"prerequisites failed: {gate.get('reason')}"
    else:
        try:
            official_manifest = _official_manifest_from_store(store, manifest, coverage=coverage)
            expected_ids = list(official_manifest["task_ids"])
            if task_ids is not None:
                supplied = [str(task_id) for task_id in task_ids]
                if set(supplied) != set(expected_ids):
                    raise ValueError(
                        "finalize requires the full official task manifest coverage "
                        f"({len(expected_ids)} tasks); got {len(set(supplied))}"
                    )
            if not agent_name:
                raise ValueError("agent_name is required to parse official summary")
            results_root = (
                Path(eval_results_root)
                if eval_results_root is not None
                else store.root / "eval_results"
            )
            answers_root_path = (
                Path(answers_root)
                if answers_root is not None
                else store.root / "answers"
            )
            summary_path = results_root / str(agent_name) / "summary.json"
            parsed = parse_mind2web2_official_summary(
                summary_path,
                expected_task_ids=expected_ids,
                agent_name=str(agent_name),
            )
            evidence_hashes = collect_mind2web2_evidence_hashes(
                summary_path=summary_path,
                eval_results_root=results_root,
                agent_name=str(agent_name),
                task_ids=expected_ids,
                answers_root=answers_root_path,
            )
            if not evidence_hashes["ok"]:
                raise ValueError(
                    "missing evidence files: "
                    + ", ".join(evidence_hashes["missing"][:10])
                )
        except (OSError, ValueError, KeyError) as exc:
            blocked_reason = str(exc)
    if blocked_reason:
        if execute:
            _update_official_loop_state(
                store,
                promoted=False,
                blocked=True,
                reason=blocked_reason,
                extra={
                    "official_gate": gate,
                    "official_blocked_reason": blocked_reason,
                    "official_score_metrics": None,
                },
            )
        return {
            "recorded": False,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "blocked": "official_validation_failed",
            "reason": blocked_reason,
            "gate": gate,
        }
    assert parsed is not None and evidence_hashes is not None and official_manifest is not None
    evidence_path = store.root / "scorer" / "mind2web2_official_evidence.json"
    evidence_document = {
        "schema": MIND2WEB2_SUMMARY_EVIDENCE_SCHEMA,
        "suite": "mind2web2",
        "run_id": manifest.get("run_id"),
        "agent_name": agent_name,
        "recorded_at": _now(),
        "coverage": official_manifest["coverage"],
        "task_count": official_manifest["task_count"],
        "metrics": parsed["metrics"],
        "summary_path": parsed["summary_path"],
        "summary_sha256": parsed["summary_sha256"],
        "evidence_hashes": evidence_hashes["files"],
        "upstream_pin": gate.get("checks", {}).get("upstream_pin"),
        "benchmark_repo": gate.get("benchmark_repo"),
        "gate_reason": gate.get("reason"),
        "official": True,
        "official_score_field": "avg_score",
    }
    if not execute:
        return {
            "recorded": False,
            "would_record": True,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "metrics": parsed["metrics"],
            "evidence_path": str(evidence_path),
            "evidence_hashes": evidence_hashes["files"],
            "summary": parsed,
            "gate": gate,
        }
    atomic_write_json(evidence_path, evidence_document)
    updated = store.record_official_score(
        parsed["metrics"]["avg_score"], evidence_path=evidence_path
    )
    updated = store.update_manifest(
        official_candidate=True,
        official=True,
        official_score_metrics=parsed["metrics"],
        official_score_evidence_sha256=sha256_file(evidence_path),
        official_summary_path=parsed["summary_path"],
        official_summary_sha256=parsed["summary_sha256"],
        official_coverage=official_manifest["coverage"],
        official_task_count=official_manifest["task_count"],
        official_gate=gate,
        official_blocked_reason=None,
        official_loop_r={
            "tier": "OFFICIAL_LOOP_R",
            "promoted": True,
            "blocked": False,
            "reason": "full official Mind2Web 2 summary validated and recorded",
        },
        official_loop_r_blocked=False,
    )
    return {
        "recorded": True,
        "official": True,
        "official_score": updated["official_score"],
        "official_leaderboard": updated["official_leaderboard"],
        "metrics": parsed["metrics"],
        "evidence_path": str(evidence_path),
        "evidence_sha256": updated.get("official_score_evidence_sha256"),
        "evidence_hashes": evidence_hashes["files"],
        "summary": parsed,
        "gate": gate,
        "manifest": updated,
    }
