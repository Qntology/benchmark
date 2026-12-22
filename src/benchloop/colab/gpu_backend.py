"""CUDA/ROCm/Vulkan detection and candle-accel Python verification.

The official benchmark runtime is Linux/Colab.  This module keeps the host
checks deterministic and records the candle-rocm-vulkan Python binding result
without ever treating a GPU micro-benchmark as an official benchmark score.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT

CANDLE_REPO_DEFAULT = REPO_ROOT.parent / "candle-rocm-vulkan"
GPU_LEDGER = REPO_ROOT / "ledger" / "candle_gpu_backend_runs.jsonl"


def _which(*names: str) -> list[str]:
    return [name for name in names if shutil.which(name)]


def _nvidia_devices() -> list[dict[str, Any]]:
    if not shutil.which("nvidia-smi"):
        return []
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    devices = []
    if completed.returncode != 0:
        return devices
    for line in completed.stdout.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split(",")]
        name = parts[0]
        memory = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        devices.append({"name": name, "memory_mib": memory})
    return devices


def _vulkan_loader_present() -> bool:
    if shutil.which("vulkaninfo"):
        return True
    if sys.platform.startswith("linux"):
        try:
            completed = subprocess.run(
                ["ldconfig", "-p"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                shell=False,
            )
            return "libvulkan.so" in completed.stdout
        except (OSError, subprocess.TimeoutExpired):
            return False
    if sys.platform == "win32":
        return Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "vulkan-1.dll").exists()
    return False


def detect_gpu_backends() -> dict[str, Any]:
    """Return tool/runtime presence, not a claim that a kernel ran."""
    cuda_tools = _which("nvcc", "nvidia-smi")
    rocm_tools = _which("hipcc", "rocminfo")
    vulkan_tools = _which("vulkaninfo")
    nvidia = _nvidia_devices()
    rocm_path = os.environ.get("ROCM_PATH") or os.environ.get("HIP_PATH")
    if not rocm_path and Path("/opt/rocm").is_dir():
        rocm_path = "/opt/rocm"
    vulkan_loader = _vulkan_loader_present()
    recommended = []
    if cuda_tools or nvidia:
        recommended.append("cuda")
    if rocm_tools or rocm_path:
        recommended.append("rocm")
    if vulkan_tools or vulkan_loader:
        recommended.append("vulkan")
    return {
        "schema": "benchmark_gpu_detection_v1",
        "cuda": {
            "tools": cuda_tools,
            "devices": nvidia,
            "available": bool(cuda_tools or nvidia),
        },
        "rocm": {
            "tools": rocm_tools,
            "path": rocm_path,
            "available": bool(rocm_tools or rocm_path),
        },
        "vulkan": {
            "tools": vulkan_tools,
            "loader": vulkan_loader,
            "available": bool(vulkan_tools or vulkan_loader),
        },
        "recommended_features": recommended,
    }


def _library_path(candle_repo: Path) -> Path:
    if sys.platform == "win32":
        name = "candle_accel_ffi.dll"
    elif sys.platform == "darwin":
        name = "libcandle_accel_ffi.dylib"
    else:
        name = "libcandle_accel_ffi.so"
    return candle_repo / "target" / "release" / name


def _run_json(command: list[str], *, cwd: Path, env: dict[str, str], timeout: int) -> dict[str, Any]:
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        shell=False,
    )
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = {
            "ok": False,
            "error": "non-json output",
            "stdout": completed.stdout[-4000:],
            "stderr": completed.stderr[-4000:],
        }
    payload.setdefault("returncode", completed.returncode)
    if completed.returncode != 0:
        payload.setdefault("ok", False)
        payload.setdefault("stderr", completed.stderr[-4000:])
    return payload


def run_candle_accel_check(
    candle_repo: Path | str | None = None,
    *,
    backend: str = "auto",
    size: int = 512,
    iters: int = 10,
    warmup: int = 2,
    verify: bool = True,
    build: bool = False,
    features: str | None = None,
    python_exe: str | None = None,
    output_path: Path | str | None = None,
    timeout: int = 1800,
    require_gpu: bool = False,
) -> dict[str, Any]:
    """Build (optionally) and run the Python binding's info + benchmark."""
    candle_repo = Path(candle_repo) if candle_repo is not None else CANDLE_REPO_DEFAULT
    python_exe = python_exe or sys.executable
    env = os.environ.copy()
    env["PYTHONPATH"] = str(candle_repo / "python") + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env.setdefault("CANDLE_VULKAN_NATIVE", "1")
    build_result: dict[str, Any] = {"requested": build, "ok": True}
    if build:
        command = ["cargo", "build", "--release", "-p", "candle-accel-ffi"]
        if features:
            command.extend(["--features", features])
        completed = subprocess.run(
            command,
            cwd=candle_repo,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
        build_result = {
            "requested": True,
            "ok": completed.returncode == 0,
            "command": command,
            "stdout_tail": completed.stdout[-4000:],
            "stderr_tail": completed.stderr[-4000:],
        }
        if completed.returncode != 0:
            report = {
                "schema": "benchmark_candle_gpu_backend_v1",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "candle_repo": str(candle_repo),
                "backend": backend,
                "build": build_result,
                "ok": False,
                "gpu_verified": False,
            }
            if output_path:
                append_gpu_report(report, output_path)
            return report
    library = (
        Path(env["CANDLE_ACCEL_LIB"])
        if env.get("CANDLE_ACCEL_LIB")
        else _library_path(candle_repo)
    )
    env["CANDLE_ACCEL_LIB"] = str(library)
    info = _run_json(
        [python_exe, "-m", "candle_accel", "info"],
        cwd=candle_repo,
        env=env,
        timeout=120,
    )
    benchmark = _run_json(
        [
            python_exe,
            "-m",
            "candle_accel",
            "benchmark",
            "--backend",
            backend,
            "--size",
            str(size),
            "--iters",
            str(iters),
            "--warmup",
            str(warmup),
            *([] if verify else ["--no-verify"]),
        ],
        cwd=candle_repo,
        env=env,
        timeout=timeout,
    )
    bench_result = benchmark.get("result") or {}
    verified = bool(bench_result.get("verified"))
    actual_backend = str(bench_result.get("backend", ""))
    device_type = str(bench_result.get("device_type", ""))
    gpu_verified = (
        actual_backend.split(":", 1)[0] in {"cuda", "rocm", "vulkan"}
        and device_type != "cpu"
        and verified
    )
    report = {
        "schema": "benchmark_candle_gpu_backend_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "candle_repo": str(candle_repo),
        "library": str(library),
        "requested_backend": backend,
        "build": build_result,
        "info": info,
        "benchmark": benchmark,
        "ok": bool(info.get("ok") and benchmark.get("ok")),
        "gpu_verified": gpu_verified,
        "correctness_verified": verified,
        "official": False,
        "official_score": None,
        "require_gpu": require_gpu,
    }
    if require_gpu and not gpu_verified:
        report["ok"] = False
        report["error"] = "GPU required but no verified CUDA/ROCm/Vulkan device was used"
    if output_path:
        append_gpu_report(report, output_path)
    return report


def append_gpu_report(report: dict[str, Any], path: Path | str | None = None) -> Path:
    destination = Path(path) if path is not None else GPU_LEDGER
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n")
    return destination


def read_gpu_reports(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else GPU_LEDGER
    if not source.exists():
        return []
    return [
        json.loads(line)
        for line in source.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]