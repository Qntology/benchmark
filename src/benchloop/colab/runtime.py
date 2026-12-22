"""Colab runtime orchestration helpers (checklist §3.1).

Pure functions so the plan can be tested on Windows without a GPU:
- Drive vault -> /content/work staging,
- Python 3.11 evaluation-worker environment plan,
- Phase A -> cmd_shutdown -> Phase B two-phase VRAM barrier.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable, Iterable

DEFAULT_WORK = "/content/work"
DEFAULT_VAULT = "/content/drive/MyDrive/qntology-bench-vault"
SYSTEM_PACKAGES = (
    "protobuf-compiler",
    "cmake",
    "pkg-config",
    "libssl-dev",
    "libasound2t64",
    "fonts-noto-cjk",
)
BROWSER_FLAGS = ("--no-sandbox", "--disable-dev-shm-usage")


def staging_plan(
    work_root: Path | str = DEFAULT_WORK,
    vault_root: Path | str = DEFAULT_VAULT,
) -> dict[str, Any]:
    work = Path(work_root)
    vault = Path(vault_root)
    return {
        "work_root": str(work),
        "vault_root": str(vault),
        "copy": [
            {"from": str(vault / "models"), "to": str(work / "models")},
            {"from": str(vault / "sccache"), "to": str(work / "sccache")},
            {"from": str(vault / "eval_vault"), "to": str(work / "eval_vault")},
            {"from": str(vault / "ledger" / "loop_cards.jsonl"), "to": str(work / "ledger" / "loop_cards.jsonl")},
        ],
        "env": {
            "PD_DATA_DIR": str(work / "pd_data"),
            "PD_MODEL_DIR": str(work / "models"),
            "SCCACHE_DIR": str(work / "sccache"),
            "LOGIS_EVAL_NOW_MS": "1790000000000",
        },
        "rule": "all runtime writes stay under /content/work; Drive is the cold vault only",
    }


def stage_from_vault(
    vault_root: Path | str,
    work_root: Path | str,
    *,
    items: Iterable[str] = ("models", "sccache", "eval_vault"),
) -> dict[str, Any]:
    """Copy the named vault items into the local work tree.

    Returns the staged and missing item names.  Existing destination content
    is replaced item-by-item so a resumed session sees a consistent snapshot.
    """
    vault = Path(vault_root)
    work = Path(work_root)
    work.mkdir(parents=True, exist_ok=True)
    staged: list[str] = []
    missing: list[str] = []
    for name in items:
        source = vault / name
        destination = work / name
        if not source.exists():
            missing.append(name)
            continue
        if destination.exists():
            if destination.is_dir():
                shutil.rmtree(destination)
            else:
                destination.unlink()
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        staged.append(name)
    return {"staged": staged, "missing": missing, "work_root": str(work)}


def eval_worker_plan(work_root: Path | str = DEFAULT_WORK) -> dict[str, Any]:
    work = Path(work_root)
    venv = work / ".venv-eval"
    return {
        "venv": str(venv),
        "python": "3.11",
        "commands": [
            ["uv", "venv", str(venv), "--python", "3.11"],
            ["apt-get", "install", "-y", *SYSTEM_PACKAGES],
        ],
        "browser_flags": list(BROWSER_FLAGS),
        "env": {
            "PD_DATA_DIR": str(work / "pd_data"),
            "PD_MODEL_DIR": str(work / "models"),
            "ORT_DYLIB_PATH": str(work / "libonnxruntime.so"),
        },
        "rule": "run patchright/upstream Python 3.11 evaluators as a subprocess worker",
    }


def phase_barrier(
    phase_a_processes: Iterable[Any],
    phase_b: Callable[[], Any],
    *,
    shutdown_cmd: str = "cmd_shutdown",
) -> dict[str, Any]:
    """Send cmd_shutdown to every Phase A process, then start Phase B.

    A process that answers is closed; a process that raises is still closed
    so the GPU barrier is not skipped.  The Phase B callable runs only after
    all Phase A processes have been shut down.
    """
    results: list[dict[str, Any]] = []
    for process in phase_a_processes:
        entry: dict[str, Any] = {"shutdown_ok": False}
        try:
            response = process.call(shutdown_cmd, {})
            entry["response"] = response
            entry["shutdown_ok"] = bool(
                isinstance(response, dict) and response.get("ok", True)
            )
        except Exception as exc:  # pragma: no cover - defensive
            entry["error"] = str(exc)
        try:
            process.close()
        except Exception:
            pass
        results.append(entry)
    all_ok = all(item["shutdown_ok"] for item in results)
    if not all_ok:
        return {
            "phase_a_shutdown": results,
            "all_shutdown_ok": False,
            "phase_b": None,
            "error": "Phase A shutdown failed; Phase B was not started",
        }
    phase_b_result = phase_b()
    return {
        "phase_a_shutdown": results,
        "all_shutdown_ok": True,
        "phase_b": phase_b_result,
        "barrier": "Phase B starts only after every Phase A process was shut down",
    }
