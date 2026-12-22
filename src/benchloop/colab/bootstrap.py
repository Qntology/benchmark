"""Bootstrap the two official-candidate suites in a Colab runtime."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .checkpoint import RunStore
from .preflight import collect_preflight

SUITE_PINS: dict[str, dict[str, Any]] = {
    "mind2web2": {
        "repo": "https://github.com/OSU-NLP-Group/Mind2Web-2",
        "commit": "1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee",
        "dataset": "osunlp/Mind2Web-2",
        "dataset_revision": "54f5b2546c30b86812d9564f4800c0c6f77deb45",
        "checkout": "Mind2Web-2",
    },
    "online-mind2web": {
        "repo": "https://github.com/OSU-NLP-Group/Online-Mind2Web",
        "commit": "1a8db93168d5d7870402b7f453160e1c557153c8",
        "dataset": "osunlp/Online-Mind2Web",
        "dataset_revision": None,
        "checkout": "Online-Mind2Web",
    },
}


def suite_pin(suite: str) -> dict[str, Any]:
    if suite not in SUITE_PINS:
        raise ValueError(
            f"Colab track supports {sorted(SUITE_PINS)}; "
            "OSWorld v2.1 needs KVM/AWS and Minecraft needs the official game harness"
        )
    return dict(SUITE_PINS[suite])


def benchmark_commit() -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() if completed.returncode == 0 else "unknown"


def plan_bootstrap(
    suite: str,
    *,
    work_root: Path | str = "/content/work",
    drive_root: Path | str = "/content/drive/MyDrive/benchmark-runs",
    run_id: str,
) -> dict[str, Any]:
    pin = suite_pin(suite)
    work = Path(work_root)
    run_dir = Path(drive_root) / run_id
    checkout = work / pin["checkout"]
    commands = [
        ["git", "clone", pin["repo"], str(checkout)],
        ["git", "-C", str(checkout), "checkout", "--detach", pin["commit"]],
    ]
    return {
        "suite": suite,
        "pin": pin,
        "work_root": str(work),
        "run_dir": str(run_dir),
        "checkout": str(checkout),
        "directories": [
            str(work),
            str(run_dir),
            str(run_dir / "logs"),
            str(run_dir / "answers"),
            str(run_dir / "cache"),
            str(run_dir / "trajectories"),
            str(run_dir / "scorer"),
            str(run_dir / "artifacts"),
        ],
        "commands": commands,
    }


def bootstrap(
    suite: str,
    *,
    run_id: str,
    work_root: Path | str = "/content/work",
    drive_root: Path | str = "/content/drive/MyDrive/benchmark-runs",
    execute: bool = False,
    runtime: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create the run layout and manifest; optionally clone upstream repos."""
    plan = plan_bootstrap(
        suite, work_root=work_root, drive_root=drive_root, run_id=run_id
    )
    for directory in plan["directories"]:
        Path(directory).mkdir(parents=True, exist_ok=True)
    if execute:
        for command in plan["commands"]:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=900,
                shell=False,
            )
            if completed.returncode != 0:
                raise RuntimeError(
                    f"bootstrap command failed: {command}\n{completed.stderr[-2000:]}"
                )
    store = RunStore(plan["run_dir"])
    if store.manifest_path.exists():
        manifest = store.load_manifest()
    else:
        pin = plan["pin"]
        manifest = store.create_run(
            run_id=run_id,
            suite=suite,
            track="official_candidate",
            code={
                "benchmark_commit": benchmark_commit(),
                "upstream_repo": pin["repo"],
                "upstream_commit": pin["commit"],
            },
            dataset={
                "hf_repo": pin["dataset"],
                "revision": pin["dataset_revision"],
                "revision_must_be_resolved": pin["dataset_revision"] is None,
            },
            runtime=runtime or collect_preflight(workdir=work_root),
            agent={"name": None, "mode": "api_or_local", "answers_per_task": 3},
            judge={"mode": "official_api", "model": None},
        )
    return {"plan": plan, "manifest": manifest, "store": store}