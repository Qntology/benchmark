"""Generic command-based rollout bridge for Online-Mind2Web v2 trajectories.

There is no bundled browser/agent.  A caller must supply an explicit command
via ``--agent-command`` or ``BENCHLOOP_ONLINE_MIND2WEB_AGENT_COMMAND``.  Task
context (including paths and a declarative write-interception policy for risky
tasks) is passed on **stdin as JSON** (never in argv).  The command must write
``trajectories/<task_id>/result.json`` and its referenced screenshots under
``trajectories/<task_id>/trajectory/``; the bridge validates the strict
``online-mind2web-v2`` schema and fails closed when no real command or clean
egress readiness is configured.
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
from .online_official import (
    ONLINE_AGENT_COMMAND_ENV,
    ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    load_run_online_official_task_manifest,
    normalize_online_task_ids,
    resolve_online_reference_lengths,
)
from .online_schema import validate_online_mind2web_artifact
from .preflight import online_clean_egress_readiness
from .runners import (
    build_write_interception_config,
    install_write_interception,
)

ONLINE_ROLLOUT_SCHEMA = "online_mind2web_rollout_v1"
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
    raw: Any = command if command is not None else environment.get(ONLINE_AGENT_COMMAND_ENV)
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


def install_online_write_interception(
    context: Any,
    config: dict[str, Any] | None = None,
    *,
    task_id: str | None = None,
    task: str | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    """Install the write-interception policy on a Playwright-like context.

    This helper does not open a browser; the real browser rollout agent owns
    the Playwright context and may call this before navigation.  The same
    declarative config is also passed to the agent command in stdin JSON.
    """
    policy = config or build_write_interception_config(
        task_id or "online-task", task, url=url
    )
    return install_write_interception(context, policy)


def build_online_rollout_task_context(
    task_id: str,
    *,
    result_path: Path | str,
    trajectory_dir: Path | str,
    instruction: str | None = None,
    task: dict[str, Any] | None = None,
    expected_reference_length: int | None = None,
    reference_date: str | None = None,
    write_interception: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "schema": "online_mind2web_rollout_task_context_v1",
        "suite": "online-mind2web",
        "task_id": task_id,
        "instruction": instruction,
        "task": task,
        "result_path": str(result_path),
        "trajectory_dir": str(trajectory_dir),
        "expected_reference_length": expected_reference_length,
        "reference_date": reference_date,
        "write_interception": write_interception,
    }


def _task_dir(run_dir: Path, task_id: str) -> Path:
    return Path(run_dir) / "trajectories" / task_id


def run_online_rollout_task(
    *,
    task_id: str,
    run_dir: Path | str,
    command: Sequence[str],
    env: dict[str, str] | None = None,
    timeout_s: float = 600.0,
    overwrite: bool = False,
    instruction: str | None = None,
    task: dict[str, Any] | None = None,
    expected_reference_length: int | None = None,
    cwd: Path | str | None = None,
) -> dict[str, Any]:
    """Run one command invocation for one Online-Mind2Web task result."""
    argv = [str(part) for part in command if str(part)]
    if not argv:
        return {
            "task_id": task_id,
            "status": "blocked",
            "blocked": "missing_agent_command",
            "error": (
                "no agent command configured (set --agent-command or "
                f"{ONLINE_AGENT_COMMAND_ENV})"
            ),
            "result_path": None,
            "command": command_metadata(None),
        }
    environment = dict(env) if env is not None else dict(os.environ)
    task_dir = _task_dir(Path(run_dir), task_id)
    trajectory_dir = task_dir / "trajectory"
    result_path = task_dir / "result.json"
    if result_path.is_file() and not overwrite:
        existing = validate_online_mind2web_artifact(
            task_id,
            result_path,
            expected_reference_length=expected_reference_length,
        )
        if existing.get("valid"):
            return {
                "task_id": task_id,
                "status": "skipped_existing",
                "result_path": str(result_path),
                "result_sha256": hashlib.sha256(result_path.read_bytes()).hexdigest(),
                "step_count": existing.get("step_count"),
                "screenshot_count": existing.get("screenshot_count"),
                "reference_length": existing.get("reference_length"),
                "command": command_metadata(argv),
                "error": None,
                "validation": existing,
            }
        return {
            "task_id": task_id,
            "status": "error",
            "blocked": "existing_invalid_result",
            "error": (
                "existing result.json is invalid; pass overwrite=True to replace: "
                + "; ".join(existing.get("errors") or [])
            ),
            "result_path": str(result_path),
            "command": command_metadata(argv),
            "validation": existing,
        }
    try:
        reference_date = eval_reference_date("online-mind2web", environment).isoformat()
    except Exception:
        reference_date = None
    task_text = None
    if isinstance(task, dict):
        task_text = task.get("instruction") or task.get("task") or task.get("task_description")
    write_config = build_write_interception_config(
        task_id,
        instruction or task_text,
        url=(task or {}).get("url") if isinstance(task, dict) else None,
    )
    context = build_online_rollout_task_context(
        task_id,
        result_path=result_path,
        trajectory_dir=trajectory_dir,
        instruction=instruction,
        task=task,
        expected_reference_length=expected_reference_length,
        reference_date=reference_date,
        write_interception=write_config,
    )
    task_dir.mkdir(parents=True, exist_ok=True)
    trajectory_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(context, ensure_ascii=False)
    run_env = dict(environment)
    run_env["BENCHLOOP_ONLINE_MIND2WEB_TASK_ID"] = str(task_id)
    run_env["BENCHLOOP_ONLINE_MIND2WEB_RESULT_PATH"] = str(result_path)
    run_env["BENCHLOOP_ONLINE_MIND2WEB_TRAJECTORY_DIR"] = str(trajectory_dir)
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
            "status": "error",
            "blocked": "timeout",
            "error": f"agent command timed out after {timeout_s}s",
            "result_path": None,
            "command": command_metadata(argv),
        }
    except OSError as exc:
        return {
            "task_id": task_id,
            "status": "blocked",
            "blocked": "launch_error",
            "error": _redact_text(
                f"agent command failed to launch ({type(exc).__name__}): {exc}",
                environment,
            ),
            "result_path": None,
            "command": command_metadata(argv),
        }
    if completed.returncode != 0:
        tail = _redact_text(
            (completed.stderr or completed.stdout or "")[-1000:], environment
        )
        return {
            "task_id": task_id,
            "status": "error",
            "blocked": None,
            "error": f"agent command exited {completed.returncode}: {tail}",
            "result_path": None,
            "command": command_metadata(argv),
        }
    if not result_path.is_file():
        return {
            "task_id": task_id,
            "status": "error",
            "blocked": "missing_result_json",
            "error": (
                f"agent command did not write result.json at {result_path} "
                "(stdout is not accepted as a fabricated result)"
            ),
            "result_path": None,
            "command": command_metadata(argv),
        }
    validation = validate_online_mind2web_artifact(
        task_id,
        result_path,
        expected_reference_length=expected_reference_length,
    )
    if not validation.get("valid"):
        return {
            "task_id": task_id,
            "status": "error",
            "blocked": "invalid_result",
            "error": (
                "invalid Online-Mind2Web v2 result: "
                + "; ".join(validation.get("errors") or [])
            ),
            "result_path": str(result_path),
            "command": command_metadata(argv),
            "validation": validation,
        }
    return {
        "task_id": task_id,
        "status": "ok",
        "result_path": str(result_path),
        "result_sha256": hashlib.sha256(result_path.read_bytes()).hexdigest(),
        "step_count": validation.get("step_count"),
        "screenshot_count": validation.get("screenshot_count"),
        "reference_length": validation.get("reference_length"),
        "command": command_metadata(argv),
        "error": None,
        "validation": validation,
    }


def run_online_mind2web_rollout(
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
    expected_reference_lengths: dict[str, Any] | str | Path | None = None,
    coverage: str | None = None,
    clean_egress_ok: bool | None = None,
    cwd: Path | str | None = None,
) -> dict[str, Any]:
    """Plan or execute one-result-per-task rollouts for Online-Mind2Web.

    ``execute=False`` is the safe default and runs no subprocess.  Execute
    requires both a real agent command and explicit clean-egress/live-web
    readiness; no browser agent is bundled or fabricated.
    """
    root = Path(run_dir)
    environment = dict(env) if env is not None else dict(os.environ)
    errors: list[str] = []
    official_manifest: dict[str, Any] | None = None
    try:
        official_manifest = load_run_online_official_task_manifest(root, coverage=coverage)
    except ValueError as exc:
        if task_ids is not None:
            try:
                info = normalize_online_task_ids(
                    task_ids, coverage=coverage, source="rollout task_ids"
                )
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
                    "rollout task ids not in official manifest: "
                    + ", ".join(unknown[:10])
                )
            if not selected:
                errors.append("rollout requires at least one task id")
    else:
        selected = []
    manifest_document: dict[str, Any] | None = None
    manifest_path = root / "run_manifest.json"
    if manifest_path.is_file():
        try:
            manifest_document = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest_document = None
    try:
        reference_lengths = resolve_online_reference_lengths(
            explicit=expected_reference_lengths,
            env=environment,
            manifest=manifest_document,
        )
    except (OSError, ValueError) as exc:
        reference_lengths = {}
        errors.append(f"expected reference lengths invalid: {exc}")
    missing_reference_lengths = [
        task_id for task_id in selected if task_id not in reference_lengths
    ]
    readiness = online_clean_egress_readiness(
        env=environment, explicit=clean_egress_ok
    )
    argv = resolve_agent_command(command, env=environment)
    metadata = command_metadata(argv)
    plan_rows = []
    for task_id in selected:
        task_dir = _task_dir(root, task_id)
        meta = (
            task_metadata.get(task_id)
            if isinstance(task_metadata, dict)
            else None
        )
        instruction = None
        task_payload = None
        if isinstance(meta, dict):
            task_payload = dict(meta)
            instruction = (
                meta.get("instruction")
                or meta.get("task_description")
                or meta.get("task")
            )
        config = build_write_interception_config(task_id, instruction)
        plan_rows.append(
            {
                "task_id": task_id,
                "result_path": str(task_dir / "result.json"),
                "trajectory_dir": str(task_dir / "trajectory"),
                "expected_reference_length": reference_lengths.get(task_id),
                "write_interception": {
                    "enabled": config["enabled"],
                    "risk_categories": config["risk"]["categories"],
                },
            }
        )
    base: dict[str, Any] = {
        "schema": ONLINE_ROLLOUT_SCHEMA,
        "suite": "online-mind2web",
        "run_dir": str(root),
        "agent_name": agent_name,
        "coverage": (official_manifest or {}).get("coverage"),
        "task_count": len(selected),
        "results_per_task": ONLINE_MIND2WEB_ANSWERS_PER_TASK,
        "reference_lengths": {
            "count": len(reference_lengths),
            "missing_count": len(missing_reference_lengths),
            "complete": bool(reference_lengths and not missing_reference_lengths),
        },
        "clean_egress": readiness,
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
                    f"{ONLINE_AGENT_COMMAND_ENV}. The bridge will not fabricate "
                    "a browser agent or trajectory."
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
    if not readiness["clean_egress_ok"]:
        base.update(
            {
                "executed": False,
                "ok": False,
                "blocked": "clean_egress_not_ready",
                "reason": (
                    "explicit clean-egress/live-web readiness is required before "
                    "live browser rollout; set BENCHLOOP_ONLINE_CLEAN_EGRESS_OK=1 "
                    "or pass clean_egress_ok=True (no network probe performed)"
                ),
                "plan": plan_rows,
            }
        )
        return base
    metadata_by_task = task_metadata or {}
    results: list[dict[str, Any]] = []
    for task_id in selected:
        meta = (
            metadata_by_task.get(task_id)
            if isinstance(metadata_by_task, dict)
            else None
        )
        instruction = None
        task_payload = None
        if isinstance(meta, dict):
            task_payload = dict(meta)
            instruction = (
                meta.get("instruction")
                or meta.get("task_description")
                or meta.get("task")
            )
        record = run_online_rollout_task(
            task_id=task_id,
            run_dir=root,
            command=argv,
            env=environment,
            timeout_s=timeout_s,
            overwrite=overwrite,
            instruction=instruction,
            task=task_payload,
            expected_reference_length=reference_lengths.get(task_id),
            cwd=cwd,
        )
        task_ok = record.get("status") in {"ok", "skipped_existing"}
        rollout_record = {
            "schema": "online_mind2web_rollout_task_result_v1",
            "task_id": task_id,
            "agent_name": agent_name,
            "status": "ok" if task_ok else "error",
            "record": record,
            "recorded_at": _now(),
        }
        rollout_dir = root / "rollout"
        rollout_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(rollout_dir / f"{task_id}.json", rollout_record)
        results.append(
            {
                "task_id": task_id,
                "status": record.get("status"),
                "error": record.get("error"),
                "blocked": record.get("blocked"),
                "result_path": record.get("result_path"),
                "result_sha256": record.get("result_sha256"),
                "step_count": record.get("step_count"),
                "screenshot_count": record.get("screenshot_count"),
            }
        )
    ok = bool(results and all(row["status"] in {"ok", "skipped_existing"} for row in results))
    base.update(
        {
            "executed": True,
            "ok": ok,
            "blocked": None if ok else "rollout_failed",
            "results": results,
            "tasks_ok": sum(
                1 for row in results if row["status"] in {"ok", "skipped_existing"}
            ),
            "tasks_failed": sum(
                1 for row in results if row["status"] not in {"ok", "skipped_existing"}
            ),
        }
    )
    return base
