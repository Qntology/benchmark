"""Generic command-based rollout bridge for Mind2Web 2 answers.

There is no bundled browser/deep-research agent.  A caller must supply an
explicit command via ``--agent-command`` or
``BENCHLOOP_MIND2WEB2_AGENT_COMMAND``.  The bridge passes task context to that
command on **stdin as JSON** (never in argv), writes ``answer_1..3.md`` under
``<run_dir>/answers/<agent_name>/<task_id>/``, validates that all 3 answers are
present and non-empty, and fails closed when no command is configured.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from ..upstream_guard import eval_reference_date
from .checkpoint import atomic_write_json
from .mind2web2_official import (
    MIND2WEB2_ANSWERS_PER_TASK,
    load_run_official_task_manifest,
    normalize_task_ids,
    validate_mind2web2_answers,
)

MIND2WEB2_ROLLOUT_SCHEMA = "mind2web2_rollout_v1"
MIND2WEB2_AGENT_COMMAND_ENV = "BENCHLOOP_MIND2WEB2_AGENT_COMMAND"
SECRET_ENV_NAMES = (
    "OPENAI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "HF_TOKEN",
    "GOOGLE_MAPS_API_KEY",
)
_SECRET_VALUE_RE = re.compile(r"(?:sk-|hf_)[A-Za-z0-9_\-]{8,}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def resolve_agent_command(
    command: str | Sequence[str] | None = None,
    *,
    env: dict[str, str] | None = None,
) -> list[str] | None:
    """Resolve the explicit agent command; never returns a fabricated default."""
    environment = env if env is not None else os.environ
    raw: Any = command if command is not None else environment.get(MIND2WEB2_AGENT_COMMAND_ENV)
    if raw is None:
        return None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    raw = parsed
                else:
                    raw = text
            except json.JSONDecodeError:
                raw = text
        if isinstance(raw, str):
            parts = shlex.split(raw, posix=(os.name != "nt"))
            return [part for part in parts if part] or None
    if isinstance(raw, (list, tuple)):
        parts = [str(part) for part in raw if str(part)]
        return parts or None
    return None


def command_metadata(argv: Sequence[str] | None) -> dict[str, Any]:
    if not argv:
        return {"configured": False, "argv_count": 0, "command_sha256": None, "executable": None}
    return {
        "configured": True,
        "argv_count": len(argv),
        "command_sha256": _sha256_text("\x00".join(str(part) for part in argv)),
        "executable": Path(str(argv[0])).name,
    }


def _redact_text(text: str, env: dict[str, str]) -> str:
    redacted = str(text or "")
    for name in SECRET_ENV_NAMES:
        value = env.get(name)
        if value and len(value) >= 4:
            redacted = redacted.replace(value, "<redacted>")
    return _SECRET_VALUE_RE.sub("<redacted>", redacted)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def build_rollout_task_context(
    task_id: str,
    answer_index: int,
    answer_path: Path | str,
    *,
    instruction: str | None = None,
    task: dict[str, Any] | None = None,
    reference_date: str | None = None,
) -> dict[str, Any]:
    return {
        "schema": "mind2web2_rollout_task_context_v1",
        "suite": "mind2web2",
        "task_id": task_id,
        "answer_index": answer_index,
        "answer_file": f"answer_{answer_index}.md",
        "answer_path": str(answer_path),
        "instruction": instruction,
        "task": task,
        "reference_date": reference_date,
    }


def run_rollout_answer(
    *,
    task_id: str,
    answer_index: int,
    answers_root: Path | str,
    agent_name: str,
    command: Sequence[str],
    env: dict[str, str] | None = None,
    timeout_s: float = 600.0,
    overwrite: bool = False,
    instruction: str | None = None,
    task: dict[str, Any] | None = None,
    cwd: Path | str | None = None,
) -> dict[str, Any]:
    """Run one command invocation for one answer; never embeds context in argv."""
    if answer_index < 1 or answer_index > MIND2WEB2_ANSWERS_PER_TASK:
        raise ValueError(
            f"answer_index must be 1..{MIND2WEB2_ANSWERS_PER_TASK}, got {answer_index}"
        )
    argv = [str(part) for part in command if str(part)]
    if not argv:
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "blocked",
            "blocked": "missing_agent_command",
            "error": "no agent command configured (set --agent-command or BENCHLOOP_MIND2WEB2_AGENT_COMMAND)",
            "answer_path": None,
            "command": command_metadata(None),
        }
    environment = dict(env) if env is not None else dict(os.environ)
    task_dir = Path(answers_root) / agent_name / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    answer_path = task_dir / f"answer_{answer_index}.md"
    if answer_path.is_file() and answer_path.read_bytes().strip() and not overwrite:
        data = answer_path.read_bytes()
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "skipped_existing",
            "answer_path": str(answer_path),
            "answer_sha256": hashlib.sha256(data).hexdigest(),
            "answer_bytes": len(data),
            "command": command_metadata(argv),
            "error": None,
        }
    try:
        reference_date = eval_reference_date("mind2web2", environment).isoformat()
    except Exception:
        reference_date = None
    context = build_rollout_task_context(
        task_id,
        answer_index,
        answer_path,
        instruction=instruction,
        task=task,
        reference_date=reference_date,
    )
    payload = json.dumps(context, ensure_ascii=False)
    run_env = dict(environment)
    run_env["BENCHLOOP_MIND2WEB2_TASK_ID"] = str(task_id)
    run_env["BENCHLOOP_MIND2WEB2_ANSWER_INDEX"] = str(answer_index)
    run_env["BENCHLOOP_MIND2WEB2_ANSWER_PATH"] = str(answer_path)
    try:
        completed = subprocess.run(
            argv,
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            env=run_env,
            cwd=str(cwd) if cwd is not None else None,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "error",
            "blocked": "timeout",
            "error": f"agent command timed out after {timeout_s}s",
            "answer_path": None,
            "command": command_metadata(argv),
        }
    except OSError as exc:
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "blocked",
            "blocked": "launch_error",
            "error": _redact_text(
                f"agent command failed to launch ({type(exc).__name__}): {exc}", environment
            ),
            "answer_path": None,
            "command": command_metadata(argv),
        }
    if completed.returncode != 0:
        tail = _redact_text((completed.stderr or completed.stdout or "")[-1000:], environment)
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "error",
            "blocked": None,
            "error": f"agent command exited {completed.returncode}: {tail}",
            "answer_path": None,
            "command": command_metadata(argv),
        }
    source = None
    if answer_path.is_file() and answer_path.read_bytes().strip():
        source = "agent_file"
    elif (completed.stdout or "").strip():
        _atomic_write_text(answer_path, completed.stdout)
        source = "stdout"
    if source is None:
        return {
            "task_id": task_id,
            "answer_index": answer_index,
            "status": "error",
            "blocked": "empty_answer",
            "error": "agent command produced no answer file and empty stdout",
            "answer_path": None,
            "command": command_metadata(argv),
        }
    data = answer_path.read_bytes()
    return {
        "task_id": task_id,
        "answer_index": answer_index,
        "status": "ok",
        "source": source,
        "answer_path": str(answer_path),
        "answer_sha256": hashlib.sha256(data).hexdigest(),
        "answer_bytes": len(data),
        "command": command_metadata(argv),
        "error": None,
    }


def run_mind2web2_rollout(
    run_dir: Path | str,
    *,
    agent_name: str,
    task_ids: Iterable[str] | None = None,
    command: str | Sequence[str] | None = None,
    env: dict[str, str] | None = None,
    timeout_s: float = 600.0,
    execute: bool = False,
    overwrite: bool = False,
    task_metadata: dict[str, dict[str, Any]] | None = None,
    coverage: str | None = None,
    cwd: Path | str | None = None,
) -> dict[str, Any]:
    """Plan or execute 3-answer rollouts for official Mind2Web 2 tasks.

    ``execute=False`` is the safe default and runs no subprocess.  A missing
    agent command is reported explicitly (``blocked: missing_agent_command``)
    and never replaced with a fake agent.
    """
    root = Path(run_dir)
    environment = dict(env) if env is not None else dict(os.environ)
    errors: list[str] = []
    official_manifest: dict[str, Any] | None = None
    try:
        official_manifest = load_run_official_task_manifest(root, coverage=coverage)
    except ValueError as exc:
        if task_ids is not None:
            try:
                info = normalize_task_ids(task_ids, coverage=coverage, source="rollout task_ids")
                official_manifest = {
                    "task_ids": info["task_ids"],
                    "coverage": info["coverage"],
                    "task_count": info["task_count"],
                }
            except ValueError as inner:
                errors.append(str(inner))
        else:
            errors.append(str(exc))
    all_ids = list((official_manifest or {}).get("task_ids") or [])
    if official_manifest is not None:
        if task_ids is None:
            selected = all_ids
        else:
            selected = [str(task_id) for task_id in task_ids]
            if len(set(selected)) != len(selected):
                errors.append("rollout task ids contain duplicates")
            unknown = [task_id for task_id in selected if task_id not in set(all_ids)]
            if unknown:
                errors.append(
                    "rollout task ids not in official manifest: " + ", ".join(unknown[:10])
                )
            if not selected:
                errors.append("rollout requires at least one task id")
    else:
        selected = []
    argv = resolve_agent_command(command, env=environment)
    metadata = command_metadata(argv)
    plan_rows = [
        {
            "task_id": task_id,
            "answers": [
                str(root / "answers" / agent_name / task_id / f"answer_{index}.md")
                for index in range(1, MIND2WEB2_ANSWERS_PER_TASK + 1)
            ],
        }
        for task_id in selected
    ]
    base: dict[str, Any] = {
        "schema": MIND2WEB2_ROLLOUT_SCHEMA,
        "suite": "mind2web2",
        "run_dir": str(root),
        "agent_name": agent_name,
        "coverage": (official_manifest or {}).get("coverage"),
        "task_count": len(selected),
        "answers_per_task": MIND2WEB2_ANSWERS_PER_TASK,
        "command": metadata,
        "errors": errors,
    }
    if not argv:
        base.update(
            {
                "executed": False,
                "ok": False,
                "blocked": "missing_agent_command",
                "reason": (
                    "no real agent command configured; set --agent-command or "
                    f"{MIND2WEB2_AGENT_COMMAND_ENV}. The bridge will not fabricate an agent or answers."
                ),
                "plan": plan_rows,
            }
        )
        return base
    if errors or not selected:
        base.update(
            {
                "executed": False,
                "ok": False,
                "blocked": "invalid_task_manifest",
                "reason": errors[0] if errors else "no tasks selected",
                "plan": plan_rows,
            }
        )
        return base
    if not execute:
        base.update(
            {
                "executed": False,
                "ok": True,
                "blocked": None,
                "plan": plan_rows,
            }
        )
        return base
    metadata_by_task = task_metadata or {}
    results: list[dict[str, Any]] = []
    for task_id in selected:
        meta = metadata_by_task.get(task_id) if isinstance(metadata_by_task, dict) else None
        instruction = None
        task_payload = None
        if isinstance(meta, dict):
            task_payload = dict(meta)
            instruction = meta.get("instruction") or meta.get("task_description") or meta.get("task")
        answer_records: list[dict[str, Any]] = []
        for index in range(1, MIND2WEB2_ANSWERS_PER_TASK + 1):
            answer_records.append(
                run_rollout_answer(
                    task_id=task_id,
                    answer_index=index,
                    answers_root=root / "answers",
                    agent_name=agent_name,
                    command=argv,
                    env=environment,
                    timeout_s=timeout_s,
                    overwrite=overwrite,
                    instruction=instruction,
                    task=task_payload,
                    cwd=cwd,
                )
            )
        validation = validate_mind2web2_answers(
            root / "answers",
            agent_name,
            [task_id],
            answers_per_task=MIND2WEB2_ANSWERS_PER_TASK,
        )
        answer_ok = all(row.get("status") in {"ok", "skipped_existing"} for row in answer_records)
        task_ok = bool(answer_ok and validation["ok"])
        first_error = next(
            (row.get("error") for row in answer_records if row.get("error")), None
        )
        if not task_ok and not first_error:
            first_error = "answer validation failed after rollout"
        record = {
            "schema": "mind2web2_rollout_task_result_v1",
            "task_id": task_id,
            "agent_name": agent_name,
            "status": "ok" if task_ok else "error",
            "answers": answer_records,
            "validation": {
                "ok": validation["ok"],
                "missing": validation["missing"],
                "empty": validation["empty"],
                "expected_answers": validation["expected_answers"],
            },
            "error": None if task_ok else first_error,
            "recorded_at": _now(),
        }
        rollout_dir = root / "rollout"
        rollout_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(rollout_dir / f"{task_id}.json", record)
        results.append(
            {
                "task_id": task_id,
                "status": record["status"],
                "error": record["error"],
                "answers": [
                    {
                        "answer_index": row.get("answer_index"),
                        "status": row.get("status"),
                        "answer_path": row.get("answer_path"),
                        "answer_sha256": row.get("answer_sha256"),
                        "error": row.get("error"),
                    }
                    for row in answer_records
                ],
                "validation": record["validation"],
            }
        )
    ok = bool(results and all(row["status"] == "ok" for row in results))
    base.update(
        {
            "executed": True,
            "ok": ok,
            "blocked": None if ok else "rollout_failed",
            "results": results,
            "tasks_ok": sum(1 for row in results if row["status"] == "ok"),
            "tasks_failed": sum(1 for row in results if row["status"] != "ok"),
        }
    )
    return base
