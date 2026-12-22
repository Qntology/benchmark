from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

SCORER_REGISTRY_PATH = REPO_ROOT / "contracts" / "official_scorer_v1.json"

MIND2WEB2_ROOT_ENV = "BENCHLOOP_MIND2WEB2_ROOT"
MIND2WEB2_PYTHON_ENV = "BENCHLOOP_MIND2WEB2_PYTHON"
MIND2WEB2_EVAL_SCRIPTS_ENV = "BENCHLOOP_MIND2WEB2_EVAL_SCRIPTS_ROOT"
MIND2WEB2_EVAL_VERSION_ENV = "BENCHLOOP_MIND2WEB2_EVAL_VERSION"

ONLINE_MIND2WEB_ROOT_ENV = "BENCHLOOP_ONLINE_MIND2WEB_ROOT"
ONLINE_MIND2WEB_PYTHON_ENV = "BENCHLOOP_ONLINE_MIND2WEB_PYTHON"

# Statuses that must never be executed without an explicit, verified gate.
BLOCKED_SCORER_STATUSES = {
    "blocked",
    "blocked_gated",
    "design_only",
    "gated",
    "unavailable",
}


def load_scorer_registry(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else SCORER_REGISTRY_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def scorer_entry(suite: str, path: Path | str | None = None) -> dict[str, Any]:
    registry = load_scorer_registry(path)
    if suite not in registry["suites"]:
        raise KeyError(f"no official scorer for suite: {suite}")
    return registry["suites"][suite]


def _environment(env: dict[str, str] | None) -> dict[str, str]:
    return dict(env) if env is not None else dict(os.environ)


def resolve_scorer_cwd(
    suite: str,
    *,
    env: dict[str, str] | None = None,
    context: dict[str, Any] | None = None,
    path: Path | str | None = None,
) -> str | None:
    """Resolve the scorer working directory without mutating the checkout.

    Both suites keep their historical Windows defaults when no override is set,
    while Colab/Linux uses ``cwd_posix`` unless the suite's ``*_ROOT`` env var
    points at the checkout.
    """
    values = context or {}
    if values.get("cwd"):
        return str(values["cwd"])
    entry = scorer_entry(suite, path)
    environment = _environment(env)
    if suite == "mind2web2":
        override = environment.get(MIND2WEB2_ROOT_ENV)
        if override:
            return str(Path(override).expanduser())
        if os.name != "nt":
            return str(entry.get("cwd_posix") or "/content/work/Mind2Web-2")
        return entry.get("cwd")
    if suite == "online-mind2web":
        override = environment.get(ONLINE_MIND2WEB_ROOT_ENV)
        if override:
            return str(Path(override).expanduser())
        if os.name != "nt":
            return str(entry.get("cwd_posix") or "/content/work/Online-Mind2Web")
        return entry.get("cwd")
    return entry.get("cwd")


def resolve_mind2web2_python_prefix(
    root: str | Path | None,
    *,
    env: dict[str, str] | None = None,
) -> list[str]:
    """Return the interpreter prefix for the Colab/Linux Mind2Web 2 command.

    Preference order:
    1. explicit ``BENCHLOOP_MIND2WEB2_PYTHON``;
    2. repo-local ``.venv/bin/python``;
    3. ``uv run python`` (the upstream documented invocation).
    """
    environment = _environment(env)
    explicit = environment.get(MIND2WEB2_PYTHON_ENV)
    if explicit:
        return [explicit]
    if root:
        venv_python = Path(root) / ".venv" / "bin" / "python"
        if venv_python.is_file():
            return [str(venv_python)]
    return ["uv", "run", "python"]


def resolve_online_mind2web_python_prefix(
    root: str | Path | None,
    *,
    env: dict[str, str] | None = None,
) -> list[str]:
    """Return the interpreter prefix for the Colab/Linux Online-Mind2Web command.

    Preference order:
    1. explicit ``BENCHLOOP_ONLINE_MIND2WEB_PYTHON``;
    2. repo-local ``.venv/bin/python``;
    3. ``python`` fallback (PATH resolution at launch time).
    """
    environment = _environment(env)
    explicit = environment.get(ONLINE_MIND2WEB_PYTHON_ENV)
    if explicit:
        return [explicit]
    if root:
        venv_python = os.path.join(str(root), ".venv", "bin", "python")
        if os.path.isfile(venv_python):
            return [venv_python]
    return ["python"]


def _is_mind2web2_posix(env: dict[str, str]) -> bool:
    return bool(env.get(MIND2WEB2_ROOT_ENV)) or os.name != "nt"


def _is_online_mind2web_posix(env: dict[str, str]) -> bool:
    return (
        bool(env.get(ONLINE_MIND2WEB_ROOT_ENV))
        or bool(env.get(ONLINE_MIND2WEB_PYTHON_ENV))
        or os.name != "nt"
    )


def render_scorer_command(
    suite: str,
    *,
    agent_name: str,
    task_id: str,
    context: dict[str, Any] | None = None,
    env: dict[str, str] | None = None,
    path: Path | str | None = None,
) -> list[str]:
    entry = scorer_entry(suite, path)
    environment = _environment(env)
    command: Any = entry.get("command")
    online_posix = suite == "online-mind2web" and _is_online_mind2web_posix(environment)
    mind2web2_posix = suite == "mind2web2" and _is_mind2web2_posix(environment)
    if mind2web2_posix or online_posix:
        posix_command = entry.get("command_posix")
        if posix_command:
            command = posix_command
    if not command:
        raise ValueError(f"no command registered for {suite} (status={entry.get('status')})")
    values: dict[str, Any] = {"agent_name": agent_name, "task_id": task_id}
    values.update(entry.get("defaults") or {})
    if online_posix:
        values.update(entry.get("defaults_posix") or {})
    if context:
        values.update(context)
    if mind2web2_posix:
        root = resolve_scorer_cwd(suite, env=environment, context=context, path=path)
        if command and command[0] == "{python}":
            prefix = resolve_mind2web2_python_prefix(root, env=environment)
            return prefix + [str(part).format(**values) for part in command[1:]]
    if online_posix:
        root = resolve_scorer_cwd(suite, env=environment, context=context, path=path)
        if command and command[0] == "{python}":
            prefix = resolve_online_mind2web_python_prefix(root, env=environment)
            return prefix + [str(part).format(**values) for part in command[1:]]
    return [str(part).format(**values) for part in command]


def missing_requirements(suite: str, env: dict[str, str] | None = None) -> list[str]:
    environment = env if env is not None else os.environ
    return [name for name in scorer_entry(suite).get("env_required", []) if not environment.get(name)]


def _blocked_result(
    suite: str,
    argv: list[str],
    *,
    blocked: str,
    reason: str,
    missing_env: list[str] | None = None,
    gate: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "suite": suite,
        "argv": argv,
        "ok": False,
        "blocked": blocked,
        "reason": reason,
        "missing_env": list(missing_env or []),
        "returncode": None,
        "stdout": "",
        "stderr": "",
    }
    if gate is not None:
        result["gate"] = gate
    if extra:
        result.update(extra)
    return result


def evaluate_scorer_gate(
    suite: str,
    *,
    env: dict[str, str] | None = None,
    context: dict[str, Any] | None = None,
    path: Path | str | None = None,
) -> dict[str, Any]:
    """Fail-closed gate for scorer statuses.

    ``blocked_gated`` Mind2Web 2 and Online-Mind2Web entries require a passed
    prerequisite report computed by the runner (official task manifest,
    per-suite result/answer coverage, reference lengths, API key, pinned/clean
    upstream, pinned dataset revision, clean benchmark commit, judge/date
    metadata, and explicit clean-egress readiness for Online-Mind2Web).
    """
    entry = scorer_entry(suite, path)
    status = str(entry.get("status") or "unknown")
    gate_kind = entry.get("prerequisite_gate")
    environment = _environment(env)
    values = context or {}
    if status not in BLOCKED_SCORER_STATUSES:
        return {"passed": True, "status": status, "reason": "scorer status is not gated"}
    if gate_kind in {"mind2web2_official_v1", "online_mind2web_official_v1"}:
        report = values.get("prerequisites")
        if isinstance(report, dict) and report.get("passed") is True:
            return {
                "passed": True,
                "status": status,
                "gate": gate_kind,
                "reason": "official prerequisites verified",
                "prerequisites": report,
            }
        reason = (
            str(report.get("reason"))
            if isinstance(report, dict) and report.get("reason")
            else "official prerequisites report missing or not passed"
        )
        return {
            "passed": False,
            "status": status,
            "gate": gate_kind,
            "reason": reason,
            "prerequisites": report if isinstance(report, dict) else None,
        }
    if gate_kind == "env_only":
        missing = missing_requirements(suite, environment)
        if missing:
            return {
                "passed": False,
                "status": status,
                "gate": gate_kind,
                "reason": "missing environment: " + ", ".join(missing),
                "missing_env": missing,
            }
        return {
            "passed": True,
            "status": status,
            "gate": gate_kind,
            "reason": "required environment present",
        }
    return {
        "passed": False,
        "status": status,
        "gate": gate_kind,
        "reason": f"scorer status {status!r} is gated/blocked; no execution path is enabled",
    }


def _prepare_mind2web2_env(
    environment: dict[str, str],
    values: dict[str, Any],
) -> dict[str, str]:
    prepared = dict(environment)
    eval_date = values.get("eval_reference_date") or values.get("MIND2WEB2_EVAL_DATE")
    if eval_date:
        prepared["MIND2WEB2_EVAL_DATE"] = str(eval_date)
    judge_model = values.get("judge_model") or values.get("MIND2WEB2_JUDGE_MODEL")
    if judge_model:
        prepared["MIND2WEB2_JUDGE_MODEL"] = str(judge_model)
    overlay_root = values.get("overlay_root") or values.get("BENCHLOOP_MIND2WEB2_OVERLAY_ROOT")
    if overlay_root:
        prepared["MIND2WEB2_OVERLAY_ROOT"] = str(overlay_root)
        prepared["BENCHLOOP_MIND2WEB2_OVERLAY_ROOT"] = str(overlay_root)
    root = values.get("upstream_root") or prepared.get(MIND2WEB2_ROOT_ENV)
    pythonpath_parts: list[str] = []
    for candidate in (overlay_root, root):
        if candidate and str(candidate) not in pythonpath_parts:
            pythonpath_parts.append(str(candidate))
    existing = prepared.get("PYTHONPATH")
    if existing:
        for part in existing.split(os.pathsep):
            if part and part not in pythonpath_parts:
                pythonpath_parts.append(part)
    if pythonpath_parts:
        prepared["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
    return prepared


def run_official_scorer(
    suite: str,
    *,
    agent_name: str,
    task_id: str,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    context: dict[str, Any] | None = None,
    timeout: float = 1800.0,
) -> dict[str, Any]:
    entry = scorer_entry(suite)
    environment = _environment(env)
    values: dict[str, Any] = dict(context or {})
    if "api_key" not in values:
        values["api_key"] = environment.get("OPENAI_API_KEY") or "<OPENAI_API_KEY>"
    try:
        argv = render_scorer_command(
            suite,
            agent_name=agent_name,
            task_id=task_id,
            context=values,
            env=environment,
        )
    except (KeyError, ValueError) as exc:
        return _blocked_result(
            suite,
            [],
            blocked="command_error",
            reason=str(exc),
        )
    gate = evaluate_scorer_gate(suite, env=environment, context=values)
    if not gate.get("passed"):
        return _blocked_result(
            suite,
            argv,
            blocked="blocked_gated" if entry.get("status") in BLOCKED_SCORER_STATUSES else "gate_failed",
            reason=str(gate.get("reason") or "scorer gate failed"),
            gate=gate,
        )
    missing = missing_requirements(suite, environment)
    if missing:
        return _blocked_result(
            suite,
            argv,
            blocked="missing_env",
            reason="missing environment: " + ", ".join(missing),
            missing_env=missing,
        )
    run_env = (
        _prepare_mind2web2_env(environment, values)
        if suite == "mind2web2"
        else environment
    )
    resolved_cwd = cwd or resolve_scorer_cwd(
        suite, env=run_env, context=values
    ) or "."
    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(resolved_cwd),
            env=run_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        return _blocked_result(
            suite,
            argv,
            blocked="timeout",
            reason=f"scorer timeout after {timeout}s",
            gate=gate,
            extra={
                "stdout": str(exc.stdout or "")[-2000:],
                "stderr": str(exc.stderr or "")[-2000:],
                "elapsed_s": round(time.monotonic() - started, 3),
            },
        )
    except OSError as exc:
        return _blocked_result(
            suite,
            argv,
            blocked="launch_error",
            reason=f"failed to launch scorer ({type(exc).__name__}): {exc}",
            gate=gate,
            extra={
                "error_type": type(exc).__name__,
                "elapsed_s": round(time.monotonic() - started, 3),
            },
        )
    return {
        "suite": suite,
        "argv": argv,
        "ok": completed.returncode == 0,
        "blocked": None,
        "reason": None,
        "missing_env": [],
        "gate": gate,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "elapsed_s": round(time.monotonic() - started, 3),
    }
