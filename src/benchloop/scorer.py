from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

SCORER_REGISTRY_PATH = REPO_ROOT / "contracts" / "official_scorer_v1.json"


def load_scorer_registry(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else SCORER_REGISTRY_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def scorer_entry(suite: str, path: Path | str | None = None) -> dict[str, Any]:
    registry = load_scorer_registry(path)
    if suite not in registry["suites"]:
        raise KeyError(f"no official scorer for suite: {suite}")
    return registry["suites"][suite]


def render_scorer_command(
    suite: str,
    *,
    agent_name: str,
    task_id: str,
    context: dict[str, Any] | None = None,
) -> list[str]:
    entry = scorer_entry(suite)
    command = entry.get("command")
    if not command:
        raise ValueError(f"no command registered for {suite} (status={entry.get('status')})")
    values: dict[str, Any] = {"agent_name": agent_name, "task_id": task_id}
    values.update(entry.get("defaults") or {})
    if context:
        values.update(context)
    return [part.format(**values) for part in command]


def missing_requirements(suite: str, env: dict[str, str] | None = None) -> list[str]:
    environment = env if env is not None else os.environ
    return [name for name in scorer_entry(suite).get("env_required", []) if not environment.get(name)]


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
    environment = env if env is not None else os.environ
    missing = missing_requirements(suite, environment)
    values: dict[str, Any] = dict(context or {})
    if "api_key" not in values:
        values["api_key"] = environment.get("OPENAI_API_KEY") or "<OPENAI_API_KEY>"
    argv = render_scorer_command(suite, agent_name=agent_name, task_id=task_id, context=values)
    if missing:
        return {
            "suite": suite,
            "argv": argv,
            "ok": False,
            "blocked": "missing_env",
            "missing_env": missing,
            "returncode": None,
            "stdout": "",
            "stderr": "",
        }
    started = time.monotonic()
    completed = subprocess.run(
        argv,
        cwd=str(cwd or entry.get("cwd") or "."),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {
        "suite": suite,
        "argv": argv,
        "ok": completed.returncode == 0,
        "blocked": None,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "elapsed_s": round(time.monotonic() - started, 3),
    }
