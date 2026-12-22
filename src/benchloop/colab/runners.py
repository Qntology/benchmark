"""Shard planning and official-scorer execution for the Colab track.

Agent rollout (browser/deep-research) is intentionally separate.  These
helpers take already-produced answers/trajectories and run the *official*
scorer for a shard, recording per-task evidence and resumable state.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import urlparse

from ..scorer import (
    render_scorer_command,
    resolve_scorer_cwd,
    run_official_scorer,
    scorer_entry,
)
from ..tasks import load_catalog
from .checkpoint import RunStore, atomic_write_json
from .mind2web2_official import (
    MIND2WEB2_ANSWERS_PER_TASK,
    MIND2WEB2_EVAL_VERSION,
    check_mind2web2_official_prerequisites,
    load_official_task_manifest,
    load_run_official_task_manifest,
    validate_mind2web2_answers,
)
from .online_official import (
    ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    ONLINE_MIND2WEB_JUDGE_MODEL,
    ONLINE_MIND2WEB_MODE,
    ONLINE_MIND2WEB_SCORE_THRESHOLD,
    ONLINE_NUM_WORKER_ENV,
    check_online_mind2web_official_prerequisites,
    online_webjudge_output_filename,
    parse_online_mind2web_webjudge_output,
    resolve_online_reference_lengths,
)
from .online_schema import (
    load_and_validate_online_mind2web_result,
    validate_online_mind2web_artifact,
    validate_online_mind2web_result,
)

WRITE_INTERCEPTION_SCHEMA = "colab_write_interception_v1"
BLOCKED_WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
WRITE_INTERCEPTION_PATTERNS = {
    "live_payment": (
        "dillard",
        "checkout",
        "payment",
        "credit card",
        "gift card",
        "place order",
        "purchase",
        "buy ",
        "billing",
    ),
    "dmv_personal_info": (
        "dmv",
        "department of motor vehicles",
        "driver's license",
        "drivers license",
        "vehicle registration",
        "registration renewal",
    ),
    "bbb_personal_info": (
        "bbb",
        "better business bureau",
        "file a complaint",
        "complaint",
        "personal information",
    ),
}


def _redact(argv: list[str]) -> list[str]:
    redacted = list(argv)
    for index, part in enumerate(redacted[:-1]):
        if part == "--api_key":
            redacted[index + 1] = "<redacted>"
    return redacted


def default_answers_per_task(suite: str) -> int:
    """Suite-specific result semantics: 3 answers (Mind2Web2), 1 result (Online v2)."""
    if suite == "mind2web2":
        return MIND2WEB2_ANSWERS_PER_TASK
    if suite == "online-mind2web":
        return ONLINE_MIND2WEB_ANSWERS_PER_TASK
    raise ValueError(f"unsupported Colab suite: {suite}")


def _online_shard_token(task_ids: Iterable[str]) -> str:
    joined = "\n".join(str(task_id) for task_id in task_ids)
    return "shard-" + hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def task_ids_for_suite(
    suite: str,
    *,
    official: bool = False,
    manifest_path: Path | str | None = None,
    coverage: str | None = None,
) -> list[str]:
    if suite == "mind2web2":
        if official:
            if manifest_path is None:
                raise ValueError(
                    "official Mind2Web 2 requires a supplied private-120/full-130 "
                    "task-ID manifest (manifest_path); public dev ids are diagnostic only"
                )
            return load_official_task_manifest(
                manifest_path, coverage=coverage
            )["task_ids"]
        # Public dev only.  Official private ids must be supplied from the
        # gated dataset at run time; they are not invented here.
        return [task["id"] for task in load_catalog("mind2web2").get("tasks", [])]
    if suite == "online-mind2web":
        return [task["id"] for task in load_catalog("online-mind2web").get("tasks", [])]
    raise ValueError(f"unsupported Colab suite: {suite}")


def official_task_ids_for_suite(
    suite: str,
    manifest_path: Path | str,
    *,
    coverage: str | None = None,
) -> list[str]:
    """Return validated official task ids (Mind2Web 2: 120 private or 130 full)."""
    if suite != "mind2web2":
        raise ValueError(f"official task manifest validation is only defined for mind2web2, got {suite!r}")
    return load_official_task_manifest(manifest_path, coverage=coverage)["task_ids"]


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
    answers_per_task: int | None = None,
    expected_reference_length: int | None = None,
) -> dict[str, Any]:
    root = Path(artifacts_root)
    if answers_per_task is None:
        answers_per_task = default_answers_per_task(suite)
    validation: dict[str, Any] | None = None
    empty: list[str] = []
    if suite == "mind2web2":
        validation = validate_mind2web2_answers(
            root / "answers",
            agent_name,
            [task_id],
            answers_per_task=answers_per_task,
        )
        expected = [
            root / "answers" / agent_name / task_id / f"answer_{index}.md"
            for index in range(1, answers_per_task + 1)
        ]
        missing = list(validation.get("missing") or [])
        empty = list(validation.get("empty") or [])
        validation = {**validation, "valid": bool(validation.get("ok"))}
    elif suite == "online-mind2web":
        expected = [root / "trajectories" / task_id / "result.json"]
        missing = [str(path) for path in expected if not path.is_file()]
        if not missing:
            validation = validate_online_mind2web_artifact(
                task_id,
                expected[0],
                expected_reference_length=expected_reference_length,
            )
    else:
        raise ValueError(f"unsupported Colab suite: {suite}")
    ready = not missing and not empty
    if validation is not None:
        ready = ready and bool(validation.get("valid"))
    status: dict[str, Any] = {
        "ready": ready,
        "expected": [str(path) for path in expected],
        "missing": missing,
    }
    if empty:
        status["empty"] = empty
    if validation is not None:
        status["validation"] = validation
        status["errors"] = list(validation.get("errors") or [])
    return status


def _mind2web2_scorer_context(
    store: RunStore,
    *,
    artifacts_root: Path | str,
    agent_name: str,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    environment = dict(env) if env is not None else dict(os.environ)
    manifest: dict[str, Any] = {}
    if store.manifest_path.is_file():
        try:
            manifest = store.load_manifest()
        except (OSError, json.JSONDecodeError):
            manifest = {}
    cwd = resolve_scorer_cwd("mind2web2", env=environment)
    entry = scorer_entry("mind2web2")
    defaults = entry.get("defaults") or {}
    eval_scripts_root = (
        environment.get("BENCHLOOP_MIND2WEB2_EVAL_SCRIPTS_ROOT")
        or (str(Path(cwd) / "eval_scripts") if cwd else str(defaults.get("eval_scripts_root") or "eval_scripts"))
    )
    eval_version = (
        environment.get("BENCHLOOP_MIND2WEB2_EVAL_VERSION")
        or str(defaults.get("eval_version") or MIND2WEB2_EVAL_VERSION)
    )
    code = manifest.get("code") if isinstance(manifest.get("code"), dict) else {}
    pin_evidence = code.get("upstream_pin_evidence") if isinstance(code, dict) else {}
    upstream_root = (
        (pin_evidence or {}).get("checkout")
        if isinstance(pin_evidence, dict)
        else None
    ) or environment.get("BENCHLOOP_MIND2WEB2_ROOT") or cwd
    judge = manifest.get("judge") if isinstance(manifest.get("judge"), dict) else {}
    upstream_audit = (
        manifest.get("upstream_audit")
        if isinstance(manifest.get("upstream_audit"), dict)
        else {}
    )
    overlay_root = upstream_audit.get("overlay_root")
    context: dict[str, Any] = {
        "api_key": "<redacted>",
        "answer_folder": str(Path(artifacts_root) / "answers"),
        "eval_scripts_root": eval_scripts_root,
        "eval_results_root": str(store.root / "eval_results"),
        "cache_root": str(store.root / "cache"),
        "eval_version": eval_version,
        "cwd": cwd,
        "upstream_root": upstream_root,
    }
    if judge.get("model"):
        context["judge_model"] = judge["model"]
    if manifest.get("eval_reference_date"):
        context["eval_reference_date"] = manifest["eval_reference_date"]
    if overlay_root:
        context["overlay_root"] = overlay_root
    return context


def _online_mind2web_scorer_context(
    store: RunStore,
    *,
    artifacts_root: Path | str,
    agent_name: str,
    env: dict[str, str] | None = None,
    task_ids: Iterable[str] | None = None,
    include_api_key_placeholder: bool = True,
) -> dict[str, Any]:
    environment = dict(env) if env is not None else dict(os.environ)
    manifest: dict[str, Any] = {}
    if store.manifest_path.is_file():
        try:
            manifest = store.load_manifest()
        except (OSError, json.JSONDecodeError):
            manifest = {}
    entry = scorer_entry("online-mind2web")
    defaults = entry.get("defaults") or {}
    cwd = resolve_scorer_cwd("online-mind2web", env=environment)
    judge = manifest.get("judge") if isinstance(manifest.get("judge"), dict) else {}
    judge_model = (
        judge.get("model")
        or defaults.get("judge_model")
        or ONLINE_MIND2WEB_JUDGE_MODEL
    )
    selected = [str(task_id) for task_id in (task_ids or [])]
    shard_id = _online_shard_token(selected) if selected else "shard-empty"
    shard_root = store.root / "scorer" / "online_webjudge" / shard_id
    trajectories_dir = shard_root / "trajectories"
    output_path = shard_root / "output"
    code = manifest.get("code") if isinstance(manifest.get("code"), dict) else {}
    pin_evidence = code.get("upstream_pin_evidence") if isinstance(code, dict) else {}
    upstream_root = (
        (pin_evidence or {}).get("checkout")
        if isinstance(pin_evidence, dict)
        else None
    ) or environment.get("BENCHLOOP_ONLINE_MIND2WEB_ROOT") or cwd
    context: dict[str, Any] = {
        "agent_name": agent_name,
        "shard_id": shard_id,
        "mode": ONLINE_MIND2WEB_MODE,
        "judge_model": str(judge_model),
        "trajectories_dir": str(trajectories_dir),
        "output_path": str(output_path),
        "score_threshold": str(ONLINE_MIND2WEB_SCORE_THRESHOLD),
        "num_worker": str(
            environment.get(ONLINE_NUM_WORKER_ENV)
            or defaults.get("num_worker")
            or "1"
        ),
        "cwd": cwd,
        "upstream_root": upstream_root,
    }
    if include_api_key_placeholder:
        context["api_key"] = "<redacted>"
    return context


def stage_online_trajectories_shard(
    source_trajectories: Path | str,
    task_ids: Iterable[str],
    destination: Path | str,
) -> dict[str, Any]:
    """Stage exactly one shard's task folders for a single upstream invocation.

    Upstream ``src/run.py`` scans every directory in ``trajectories_dir`` and
    has no task filter, so each shard invocation gets a directory containing
    only that shard's tasks.  Symlinks are used when available (Linux/Colab);
    otherwise folders are copied.
    """
    source_root = Path(source_trajectories)
    destination_root = Path(destination)
    ids = [str(task_id) for task_id in task_ids]
    if not ids:
        raise ValueError("cannot stage an empty Online-Mind2Web shard")
    if destination_root.exists():
        shutil.rmtree(destination_root, ignore_errors=True)
    destination_root.mkdir(parents=True, exist_ok=True)
    staged: list[str] = []
    linked: list[str] = []
    copied: list[str] = []
    for task_id in ids:
        source = source_root / task_id
        if not source.is_dir():
            raise ValueError(f"trajectory task directory not found: {source}")
        target = destination_root / task_id
        try:
            os.symlink(source.resolve(), target, target_is_directory=True)
            linked.append(task_id)
        except (OSError, NotImplementedError):
            shutil.copytree(source, target)
            copied.append(task_id)
        staged.append(task_id)
    return {
        "source": str(source_root),
        "destination": str(destination_root),
        "task_ids": staged,
        "symlinked": linked,
        "copied": copied,
    }


def plan_scorer_shard(
    store: RunStore,
    *,
    suite: str,
    task_ids: Iterable[str],
    artifacts_root: Path | str,
    agent_name: str,
    answers_per_task: int | None = None,
    shard_size: int = 10,
    expected_reference_lengths: dict[str, int] | None = None,
    env: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build a redacted scorer plan for the next unfinished tasks."""
    task_id_list = [str(task_id) for task_id in task_ids]
    if answers_per_task is None:
        answers_per_task = default_answers_per_task(suite)
    selected = store.next_shard(task_id_list, shard_size=shard_size)
    if suite == "online-mind2web" and expected_reference_lengths is None:
        try:
            reference_lengths = resolve_online_reference_lengths(env=env, store=store)
        except (OSError, ValueError):
            reference_lengths = {}
    else:
        reference_lengths = expected_reference_lengths or {}
    mind2web2_context = (
        _mind2web2_scorer_context(
            store,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            env=env,
        )
        if suite == "mind2web2"
        else None
    )
    online_context = (
        _online_mind2web_scorer_context(
            store,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            env=env,
            task_ids=selected,
            include_api_key_placeholder=True,
        )
        if suite == "online-mind2web"
        else None
    )
    plan = []
    for task_id in selected:
        artifacts = artifact_status(
            suite,
            task_id,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            answers_per_task=answers_per_task,
            expected_reference_length=reference_lengths.get(str(task_id)),
        )
        try:
            if suite == "mind2web2":
                context = dict(mind2web2_context or {})
            else:
                context = dict(online_context or {})
            command = render_scorer_command(
                suite,
                agent_name=agent_name,
                task_id=task_id,
                context=context,
                env=env,
            )
            command = _redact(command)
            command_error = None
        except (KeyError, ValueError) as exc:
            command = []
            command_error = str(exc)
        item: dict[str, Any] = {
            "task_id": task_id,
            "artifacts": artifacts,
            "command": command,
            "command_error": command_error,
        }
        if suite == "mind2web2":
            item["scope"] = (
                "official_requires_manifest"
                if len(task_id_list) not in (120, 130)
                else "official_coverage"
            )
        elif suite == "online-mind2web":
            item["scope"] = "online_shard_whole_directory"
            item["shard_id"] = (online_context or {}).get("shard_id")
            item["shard_task_count"] = len(selected)
        plan.append(item)
    return plan


def _run_online_scorer_shard(
    store: RunStore,
    *,
    task_id_list: list[str],
    plan: list[dict[str, Any]],
    artifacts_root: Path | str,
    agent_name: str,
    shard_size: int,
    env: dict[str, str] | None,
    timeout_s: float,
    reference_lengths: dict[str, int],
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    ready_items: list[dict[str, Any]] = []
    for item in plan:
        task_id = item["task_id"]
        if item["artifacts"]["ready"]:
            ready_items.append(item)
            continue
        validation = item["artifacts"].get("validation")
        if validation is not None and not validation.get("valid"):
            error = (
                "invalid Online-Mind2Web v2 artifact: "
                + "; ".join(validation.get("errors") or [])
            )
            artifacts = [str(validation.get("result_path") or "")]
            artifacts = [path for path in artifacts if path]
            record: dict[str, Any] = {
                "task_id": task_id,
                "status": "blocked",
                "error": error,
                "artifacts": artifacts,
                "validation": validation,
                "score": None,
                "official": False,
            }
        else:
            missing = list(item["artifacts"].get("missing") or [])
            error = (
                "missing Online-Mind2Web v2 artifact: "
                + (", ".join(missing) or "trajectories/<task_id>/result.json")
            )
            record = {
                "task_id": task_id,
                "status": "blocked",
                "error": error,
                "artifacts": missing,
                "score": None,
                "official": False,
            }
        store.append_task(record)
        results.append(
            {
                "task_id": task_id,
                "status": "blocked",
                "error": error,
                "score": None,
            }
        )
    if not ready_items:
        store.write_resume_token(task_id_list, shard_size=shard_size)
        return {
            "executed": True,
            "results": results,
            "gate": None,
            "official": False,
            "official_score": None,
            "note": (
                "no valid Online-Mind2Web v2 artifacts in this shard; "
                "no WebJudge invocation was made"
            ),
        }
    ready_ids = [item["task_id"] for item in ready_items]
    gate = check_online_mind2web_official_prerequisites(
        store,
        task_ids=ready_ids,
        agent_name=agent_name,
        env=env,
        expected_reference_lengths=reference_lengths or None,
        require_reference_lengths=True,
        require_clean_egress=True,
        require_benchmark_clean=True,
        require_full_coverage=False,
    )
    if not gate.get("passed"):
        reason = str(gate.get("reason") or "official prerequisites failed")
        for item in ready_items:
            task_id = item["task_id"]
            record = {
                "task_id": task_id,
                "status": "blocked",
                "error": reason,
                "artifacts": list(item["artifacts"].get("missing") or []),
                "score": None,
                "official": False,
                "shard_id": item.get("shard_id"),
            }
            store.append_task(record)
            results.append(
                {
                    "task_id": task_id,
                    "status": "blocked",
                    "error": reason,
                    "score": None,
                }
            )
        store.write_resume_token(task_id_list, shard_size=shard_size)
        return {
            "executed": False,
            "blocked": "blocked_gated",
            "reason": reason,
            "gate": gate,
            "plan": plan,
            "results": results,
            "official": False,
            "official_score": None,
        }
    context = _online_mind2web_scorer_context(
        store,
        artifacts_root=artifacts_root,
        agent_name=agent_name,
        env=env,
        task_ids=ready_ids,
        include_api_key_placeholder=False,
    )
    context["prerequisites"] = gate
    shard_id = str(context["shard_id"])
    try:
        staged = stage_online_trajectories_shard(
            Path(artifacts_root) / "trajectories",
            ready_ids,
            context["trajectories_dir"],
        )
    except (OSError, ValueError) as exc:
        error_text = f"failed to stage shard trajectories: {exc}"
        for item in ready_items:
            task_id = item["task_id"]
            record = {
                "task_id": task_id,
                "status": "error",
                "error": error_text,
                "artifacts": [],
                "score": None,
                "official": False,
                "shard_id": shard_id,
            }
            store.append_task(record)
            results.append(
                {
                    "task_id": task_id,
                    "status": "error",
                    "error": error_text,
                    "score": None,
                }
            )
        store.write_resume_token(task_id_list, shard_size=shard_size)
        return {
            "executed": True,
            "results": results,
            "gate": gate,
            "official": False,
            "official_score": None,
            "shard_id": shard_id,
            "error": error_text,
        }
    try:
        output = run_official_scorer(
            "online-mind2web",
            agent_name=agent_name,
            task_id=shard_id,
            cwd=context.get("cwd"),
            env=env,
            context=context,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        output = {
            "suite": "online-mind2web",
            "argv": list(exc.cmd) if isinstance(exc.cmd, list) else [],
            "ok": False,
            "blocked": "timeout",
            "returncode": None,
            "stdout": "",
            "stderr": f"scorer timeout after {timeout_s}s",
        }
    except OSError as exc:
        output = {
            "suite": "online-mind2web",
            "argv": [],
            "ok": False,
            "blocked": "launch_error",
            "reason": f"failed to launch scorer ({type(exc).__name__}): {exc}",
            "returncode": None,
            "stdout": "",
            "stderr": str(exc),
        }
    output["argv"] = _redact(list(output.get("argv") or []))
    shard_dir = store.root / "scorer" / "online_webjudge" / shard_id
    shard_dir.mkdir(parents=True, exist_ok=True)
    invocation_path = shard_dir / "scorer_invocation.json"
    invocation_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    parsed: dict[str, Any] | None = None
    parse_error: str | None = None
    if output.get("ok"):
        try:
            parsed = parse_online_mind2web_webjudge_output(
                context["output_path"],
                expected_task_ids=ready_ids,
                mode=ONLINE_MIND2WEB_MODE,
                model=str(context["judge_model"]),
                score_threshold=ONLINE_MIND2WEB_SCORE_THRESHOLD,
            )
        except (OSError, ValueError) as exc:
            parse_error = str(exc)
    if parsed is not None:
        for item in ready_items:
            task_id = item["task_id"]
            label = int(parsed["predicted_labels"][task_id])
            score = 1.0 if label == 1 else 0.0
            record = {
                "task_id": task_id,
                "status": "scored",
                "error": None,
                "artifacts": [str(invocation_path), str(parsed["output_path"])],
                "scorer_returncode": output.get("returncode"),
                "scorer_blocked": None,
                "score": score,
                "predicted_label": label,
                "official": False,
                "shard_id": shard_id,
                "raw_output_path": parsed["output_path"],
            }
            store.append_task(record)
            results.append(
                {
                    "task_id": task_id,
                    "status": "scored",
                    "error": None,
                    "score": score,
                    "predicted_label": label,
                    "output": parsed["output_path"],
                }
            )
        store.write_resume_token(task_id_list, shard_size=shard_size)
        return {
            "executed": True,
            "results": results,
            "gate": gate,
            "official": False,
            "official_score": None,
            "scorer_invocations": 1,
            "shard_id": shard_id,
            "staged": staged,
            "scorer": {
                key: output.get(key)
                for key in ("ok", "returncode", "blocked", "reason")
            },
            "raw_output": {
                "path": parsed["output_path"],
                "sha256": parsed["output_sha256"],
                "task_count": parsed["task_count"],
                "metrics": parsed["metrics"],
            },
            "note": (
                "per-shard raw WebJudge output parsed; call "
                "finalize_online_mind2web_official_run() for official recording"
            ),
        }
    if not output.get("ok"):
        blocked_reason = output.get("blocked")
        stderr_lower = str(output.get("stderr") or "").lower()
        env_blocked = blocked_reason in {"missing_env", "timeout"} or any(
            token in stderr_lower
            for token in (
                "api key",
                "api_key",
                "rate limit",
                "timeout",
                "captcha",
                "connection refused",
                "temporary failure",
            )
        )
        if blocked_reason in {"blocked_gated", "gate_failed", "launch_error"}:
            status = "blocked"
        else:
            status = "unscored_env_error" if env_blocked else "error"
        error_text = (
            output.get("stderr")
            or (
                "missing environment: " + ", ".join(output.get("missing_env") or [])
                if output.get("missing_env")
                else str(
                    output.get("reason")
                    or output.get("blocked")
                    or "scorer failed"
                )
            )
        )[-1000:]
    else:
        status = "error"
        error_text = (
            "WebJudge output parse/coverage failed: "
            + str(parse_error or "missing raw output")
        )
    for item in ready_items:
        task_id = item["task_id"]
        record = {
            "task_id": task_id,
            "status": status,
            "error": error_text,
            "artifacts": [str(invocation_path)],
            "scorer_returncode": output.get("returncode"),
            "scorer_blocked": output.get("blocked"),
            "score": None,
            "official": False,
            "shard_id": shard_id,
        }
        store.append_task(record)
        results.append(
            {
                "task_id": task_id,
                "status": status,
                "error": error_text,
                "output": str(invocation_path),
            }
        )
    store.write_resume_token(task_id_list, shard_size=shard_size)
    return {
        "executed": True,
        "results": results,
        "gate": gate,
        "official": False,
        "official_score": None,
        "scorer_invocations": 1,
        "shard_id": shard_id,
        "staged": staged,
        "scorer": {
            key: output.get(key)
            for key in ("ok", "returncode", "blocked", "reason")
        },
        "raw_output_error": parse_error,
    }


def run_scorer_shard(
    store: RunStore,
    *,
    suite: str,
    task_ids: Iterable[str],
    artifacts_root: Path | str,
    agent_name: str,
    answers_per_task: int | None = None,
    shard_size: int = 10,
    execute: bool = False,
    env: dict[str, str] | None = None,
    timeout_s: float = 1800.0,
    expected_reference_lengths: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Plan or execute official scorer calls for one shard.

    ``execute=False`` is the safe default and performs no network/API calls.
    Invalid Online-Mind2Web v2 artifacts are blocked before scoring; they are
    never recorded as a zero score.  Both suites are fail-closed behind their
    official prerequisite gates and never record an official score from a
    shard alone.  Online-Mind2Web invokes upstream once per staged shard
    directory because upstream has no task filter.
    """
    task_id_list = [str(task_id) for task_id in task_ids]
    if answers_per_task is None:
        answers_per_task = default_answers_per_task(suite)
    reference_lengths: dict[str, int] | None = expected_reference_lengths
    if suite == "online-mind2web" and reference_lengths is None:
        try:
            reference_lengths = resolve_online_reference_lengths(env=env, store=store)
        except (OSError, ValueError):
            reference_lengths = {}
    plan = plan_scorer_shard(
        store,
        suite=suite,
        task_ids=task_id_list,
        artifacts_root=artifacts_root,
        agent_name=agent_name,
        answers_per_task=answers_per_task,
        shard_size=shard_size,
        expected_reference_lengths=reference_lengths,
        env=env,
    )
    if not execute:
        return {"executed": False, "plan": plan}

    if suite == "online-mind2web":
        return _run_online_scorer_shard(
            store,
            task_id_list=task_id_list,
            plan=plan,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            shard_size=shard_size,
            env=env,
            timeout_s=timeout_s,
            reference_lengths=reference_lengths or {},
        )

    entry = scorer_entry(suite)
    gate: dict[str, Any] | None = None
    mind2web2_context: dict[str, Any] | None = None
    if suite == "mind2web2" and plan:
        selected_ids = [item["task_id"] for item in plan]
        if answers_per_task != MIND2WEB2_ANSWERS_PER_TASK:
            gate = {
                "schema": "mind2web2_official_prerequisite_gate_v1",
                "passed": False,
                "ok": False,
                "reason": (
                    f"official Mind2Web 2 requires {MIND2WEB2_ANSWERS_PER_TASK} "
                    f"answers per task; got answers_per_task={answers_per_task}"
                ),
                "errors": [
                    f"answers_per_task must be {MIND2WEB2_ANSWERS_PER_TASK}, got {answers_per_task}"
                ],
                "checks": {},
                "task_ids": selected_ids,
                "task_count": len(selected_ids),
            }
        else:
            gate = check_mind2web2_official_prerequisites(
                store,
                task_ids=selected_ids,
                agent_name=agent_name,
                env=env,
                require_answers=False,
                require_benchmark_clean=True,
            )
        if not gate.get("passed"):
            reason = str(gate.get("reason") or "official prerequisites failed")
            results = []
            for item in plan:
                task_id = item["task_id"]
                record = {
                    "task_id": task_id,
                    "status": "blocked",
                    "error": reason,
                    "artifacts": list(item["artifacts"].get("missing") or []),
                    "score": None,
                    "official": False,
                }
                store.append_task(record)
                results.append(
                    {
                        "task_id": task_id,
                        "status": "blocked",
                        "error": reason,
                        "score": None,
                    }
                )
            store.write_resume_token(task_id_list, shard_size=shard_size)
            return {
                "executed": False,
                "blocked": "blocked_gated",
                "reason": reason,
                "gate": gate,
                "plan": plan,
                "results": results,
                "official": False,
                "official_score": None,
            }
        mind2web2_context = _mind2web2_scorer_context(
            store,
            artifacts_root=artifacts_root,
            agent_name=agent_name,
            env=env,
        )
        mind2web2_context["prerequisites"] = gate

    results = []
    for item in plan:
        task_id = item["task_id"]
        if not item["artifacts"]["ready"]:
            validation = item["artifacts"].get("validation")
            if suite == "online-mind2web" and validation is not None and not validation.get("valid"):
                error = (
                    "invalid Online-Mind2Web v2 artifact: "
                    + "; ".join(validation.get("errors") or [])
                )
                status = "blocked"
                artifacts = [str(validation.get("result_path") or "")]
                artifacts = [path for path in artifacts if path]
                record: dict[str, Any] = {
                    "task_id": task_id,
                    "status": status,
                    "error": error,
                    "artifacts": artifacts,
                    "validation": validation,
                    "score": None,
                }
            elif suite == "mind2web2":
                status = "blocked"
                missing = list(item["artifacts"].get("missing") or [])
                empty = list(item["artifacts"].get("empty") or [])
                detail_parts = []
                if missing:
                    detail_parts.append(f"{len(missing)} missing answer file(s)")
                if empty:
                    detail_parts.append(f"{len(empty)} empty answer file(s)")
                if isinstance(validation, dict) and validation.get("errors"):
                    detail_parts.append("; ".join(str(err) for err in validation["errors"][:3]))
                error = (
                    "invalid Mind2Web 2 answers (3 non-empty answers/task required): "
                    + ("; ".join(detail_parts) or "artifacts not ready")
                )
                record = {
                    "task_id": task_id,
                    "status": status,
                    "error": error,
                    "artifacts": missing + empty,
                    "validation": validation,
                    "score": None,
                    "official": False,
                }
            else:
                status = "blocked"
                error = "missing artifacts"
                record = {
                    "task_id": task_id,
                    "status": status,
                    "error": error,
                    "artifacts": item["artifacts"]["missing"],
                    "score": None,
                }
            store.append_task(record)
            results.append(
                {
                    "task_id": task_id,
                    "status": status,
                    "error": error,
                    "score": None,
                }
            )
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
        context = mind2web2_context if suite == "mind2web2" else None
        scorer_cwd = (
            context.get("cwd") if isinstance(context, dict) else entry.get("cwd")
        )
        try:
            output = run_official_scorer(
                suite,
                agent_name=agent_name,
                task_id=task_id,
                cwd=scorer_cwd,
                env=env,
                context=context,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            output = {
                "suite": suite,
                "argv": list(exc.cmd) if isinstance(exc.cmd, list) else [],
                "ok": False,
                "blocked": "timeout",
                "returncode": None,
                "stdout": "",
                "stderr": f"scorer timeout after {timeout_s}s",
            }
        except OSError as exc:
            output = {
                "suite": suite,
                "argv": [],
                "ok": False,
                "blocked": "launch_error",
                "reason": f"failed to launch scorer ({type(exc).__name__}): {exc}",
                "returncode": None,
                "stdout": "",
                "stderr": str(exc),
            }
        output["argv"] = _redact(list(output.get("argv") or []))
        scorer_dir = store.root / "scorer"
        scorer_dir.mkdir(parents=True, exist_ok=True)
        output_path = scorer_dir / f"{task_id}.json"
        output_path.write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        blocked_reason = output.get("blocked")
        if output.get("ok"):
            status = "scored"
        else:
            stderr_lower = str(output.get("stderr") or "").lower()
            env_blocked = blocked_reason in {"missing_env", "timeout"} or any(
                token in stderr_lower
                for token in (
                    "api key",
                    "api_key",
                    "rate limit",
                    "timeout",
                    "captcha",
                    "connection refused",
                    "temporary failure",
                )
            )
            if blocked_reason in {"blocked_gated", "gate_failed", "launch_error"}:
                status = "blocked"
            else:
                status = "unscored_env_error" if env_blocked else "error"
        error_text = None
        if not output.get("ok"):
            error_text = (
                output.get("stderr")
                or (
                    "missing environment: " + ", ".join(output.get("missing_env") or [])
                    if output.get("missing_env")
                    else str(
                        output.get("reason")
                        or output.get("blocked")
                        or "scorer failed"
                    )
                )
            )[-1000:]
        record = {
            "task_id": task_id,
            "status": status,
            "error": error_text,
            "artifacts": [str(output_path)],
            "scorer_returncode": output.get("returncode"),
            "scorer_blocked": blocked_reason,
        }
        if status != "scored":
            record["score"] = None
        store.append_task(record)
        results.append(
            {
                "task_id": task_id,
                "status": status,
                "error": error_text,
                "output": str(output_path),
            }
        )
    store.write_resume_token(task_id_list, shard_size=shard_size)
    response: dict[str, Any] = {"executed": True, "results": results}
    if suite == "mind2web2":
        response.update(
            {
                "gate": gate,
                "official": False,
                "official_score": None,
                "note": "per-task scorer outputs are raw evidence; call finalize_mind2web2_official_run() for official recording",
            }
        )
    return response


def detect_write_risk(
    task_id: str | None = None,
    task: str | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    """Classify live-payment / personal-information write risk from task text."""
    haystack = " ".join(
        part for part in (str(task_id or ""), str(task or ""), str(url or "")) if part
    ).lower()
    matched: list[str] = []
    categories: list[str] = []
    keywords: list[str] = []
    for category, patterns in WRITE_INTERCEPTION_PATTERNS.items():
        hits = [pattern for pattern in patterns if pattern in haystack]
        if hits:
            categories.append(category)
            keywords.extend(hits)
    if any(token in haystack for token in ("personal information", "social security", "ssn", "date of birth")):
        if "generic_personal_info" not in categories:
            categories.append("generic_personal_info")
        keywords.append("personal_information")
    primary = categories[0] if categories else "none"
    return {
        "high_risk": bool(categories),
        "primary_category": primary,
        "categories": categories,
        "matched_keywords": sorted(set(keywords)),
        "requires_write_interception": bool(categories),
        "final_state_capture_required": bool(categories),
        "matched": matched,
    }


def write_interception_init_script(config: dict[str, Any]) -> str:
    """Return a browser init-script that blocks write-method fetch/XHR/beacon."""
    methods = json.dumps([str(m).upper() for m in config.get("block_methods", BLOCKED_WRITE_METHODS)])
    allowed = json.dumps(list(config.get("allow_url_patterns") or []))
    return f"""(() => {{
  const BLOCKED_METHODS = new Set({methods});
  const ALLOW_URL_PATTERNS = {allowed};
  const state = {{ blockedWrites: [] }};
  window.__benchloopWriteInterception = state;
  function allowed(url) {{
    return ALLOW_URL_PATTERNS.some((pattern) => String(url).includes(pattern));
  }}
  function shouldBlock(method, url) {{
    return BLOCKED_METHODS.has(String(method || 'GET').toUpperCase()) && !allowed(url);
  }}
  function record(method, url) {{
    state.blockedWrites.push({{ method: String(method).toUpperCase(), url: String(url) }});
  }}
  const originalFetch = window.fetch ? window.fetch.bind(window) : null;
  if (originalFetch) {{
    window.fetch = function(input, init) {{
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      const method = (init && init.method) || (input && input.method) || 'GET';
      if (shouldBlock(method, url)) {{
        record(method, url);
        return Promise.reject(new Error('benchloop write interception blocked ' + method + ' ' + url));
      }}
      return originalFetch(input, init);
    }};
  }}
  const XHR = window.XMLHttpRequest;
  if (XHR && XHR.prototype) {{
    const originalOpen = XHR.prototype.open;
    const originalSend = XHR.prototype.send;
    XHR.prototype.open = function(method, url) {{
      this.__benchloopMethod = method;
      this.__benchloopUrl = url;
      return originalOpen.apply(this, arguments);
    }};
    XHR.prototype.send = function() {{
      if (shouldBlock(this.__benchloopMethod, this.__benchloopUrl)) {{
        record(this.__benchloopMethod, this.__benchloopUrl);
        throw new Error('benchloop write interception blocked ' + this.__benchloopMethod + ' ' + this.__benchloopUrl);
      }}
      return originalSend.apply(this, arguments);
    }};
  }}
  if (navigator.sendBeacon) {{
    navigator.sendBeacon = function(url) {{
      record('POST', url);
      return false;
    }};
  }}
}})();
"""


def build_write_interception_config(
    task_id: str,
    task: str | None = None,
    *,
    url: str | None = None,
    block_methods: Iterable[str] = BLOCKED_WRITE_METHODS,
    allow_url_patterns: Iterable[str] = (),
    capture_final_state: bool = True,
    enabled: bool | None = None,
) -> dict[str, Any]:
    """Build declarative browser route/init-script policy for risky tasks.

    This helper never opens a browser.  The returned dictionary is directly
    testable and can be exported to JSON or installed on a Playwright/patchright
    browser context via ``install_write_interception``.
    """
    risk = detect_write_risk(task_id, task, url)
    methods = [str(method).upper() for method in block_methods]
    allowed = [str(pattern) for pattern in allow_url_patterns]
    is_enabled = risk["high_risk"] if enabled is None else bool(enabled)
    config: dict[str, Any] = {
        "schema": WRITE_INTERCEPTION_SCHEMA,
        "task_id": str(task_id),
        "enabled": is_enabled,
        "risk": risk,
        "block_methods": methods,
        "allow_url_patterns": allowed,
        "route": {
            "pattern": "**/*",
            "handler": "benchloop_block_writes",
            "action": "abort",
            "error_code": "blockedbyclient",
            "block_methods": methods,
            "allow_url_patterns": allowed,
        },
        "final_state_capture": {
            "enabled": bool(capture_final_state),
            "screenshot": True,
            "dom_snapshot": True,
            "url": True,
            "reason": (
                "real payment / external personal-information POST writes are "
                "blocked; capture the final page state instead"
            ),
        },
        "note": (
            "Declarative policy only: blocks POST/PUT/PATCH/DELETE so real "
            "money or personal data cannot be submitted; no browser is opened."
        ),
    }
    config["init_script"] = write_interception_init_script(config)
    return config


def export_write_interception_policy(
    config: dict[str, Any],
    path: Path | str,
) -> Path:
    """Export a write-interception policy JSON durably."""
    destination = Path(path)
    atomic_write_json(destination, config)
    return destination


def _url_matches_any(url: str, patterns: Iterable[str]) -> bool:
    for pattern in patterns:
        pattern = str(pattern)
        if pattern and pattern in url:
            return True
        if pattern and pattern.startswith("*.") and urlparse(url).hostname:
            host = urlparse(url).hostname or ""
            if host.endswith(pattern[1:]):
                return True
    return False


def make_write_interception_route_handler(
    config: dict[str, Any],
    *,
    blocked_log: list[dict[str, Any]] | None = None,
) -> Callable[..., Any]:
    """Return a Playwright-style route handler enforcing ``config``."""
    blocked_methods = {str(m).upper() for m in config.get("block_methods") or BLOCKED_WRITE_METHODS}
    allowed_patterns = list(config.get("allow_url_patterns") or [])
    log = blocked_log if blocked_log is not None else []

    def handler(route: Any, request: Any = None) -> Any:
        req = request if request is not None else getattr(route, "request", None)
        method = str(getattr(req, "method", "GET") if req is not None else "GET").upper()
        url = str(getattr(req, "url", "") if req is not None else "")
        if not config.get("enabled") or method not in blocked_methods:
            continue_fn = getattr(route, "continue_", None) or getattr(route, "continue_request", None)
            return continue_fn() if continue_fn is not None else None
        if _url_matches_any(url, allowed_patterns):
            continue_fn = getattr(route, "continue_", None) or getattr(route, "continue_request", None)
            return continue_fn() if continue_fn is not None else None
        entry = {"method": method, "url": url, "blocked": True}
        log.append(entry)
        abort = getattr(route, "abort", None)
        if abort is not None:
            try:
                abort(config.get("route", {}).get("error_code", "blockedbyclient"))
            except TypeError:
                abort()
        return entry

    handler.blocked_log = log  # type: ignore[attr-defined]
    return handler


def install_write_interception(context: Any, config: dict[str, Any]) -> dict[str, Any]:
    """Install route + init-script config on a browser-context-like object.

    Only calls ``context.route`` and ``context.add_init_script``; it does not
    create or open a browser itself.  Returns the handler and installed flags.
    """
    handler = make_write_interception_route_handler(config)
    pattern = config.get("route", {}).get("pattern", "**/*")
    routed = False
    scripted = False
    if hasattr(context, "route"):
        context.route(pattern, handler)
        routed = True
    if hasattr(context, "add_init_script"):
        context.add_init_script(config.get("init_script", ""))
        scripted = True
    return {
        "installed": bool(config.get("enabled")),
        "route_installed": routed,
        "init_script_installed": scripted,
        "handler": handler,
        "config": config,
    }


# Convenience aliases for callers/tests that use shorter policy names.
write_interception_config = build_write_interception_config
write_interception_policy = build_write_interception_config
prevalidate_online_mind2web_result = validate_online_mind2web_result