"""Colab/runtime preflight without third-party dependencies.

The report records capabilities and secret *presence* only.  It never prints
or stores secret values.  It is safe to run on a local Windows host too; the
``is_colab`` flag and warnings make the difference explicit.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .gpu_backend import detect_gpu_backends

SECRET_NAMES = ("HF_TOKEN", "OPENAI_API_KEY")
ONLINE_CLEAN_EGRESS_ENV = "BENCHLOOP_ONLINE_CLEAN_EGRESS_OK"


def online_clean_egress_readiness(
    *,
    env: dict[str, str] | None = None,
    explicit: bool | None = None,
) -> dict[str, Any]:
    """Explicit clean-egress/live-web readiness attestation (no probes).

    Online-Mind2Web requires live web access from a clean egress IP.  This
    helper never performs a network probe; it records an operator attestation
    from ``BENCHLOOP_ONLINE_CLEAN_EGRESS_OK=1`` or an explicit config value.
    """
    environment = env if env is not None else os.environ
    raw = environment.get(ONLINE_CLEAN_EGRESS_ENV)
    if explicit is not None:
        ok = bool(explicit)
        source = "explicit"
    elif raw is not None:
        ok = str(raw).strip() == "1"
        source = "env"
    else:
        ok = False
        source = "missing"
    return {
        "schema": "online_mind2web_readiness_v1",
        "clean_egress_ok": ok,
        "source": source,
        "env_var": ONLINE_CLEAN_EGRESS_ENV,
        "live_web_required": True,
        "network_probe_performed": False,
        "note": (
            "Operator attestation only; no network probe was performed. "
            "Official Online-Mind2Web execution requires explicit readiness."
        ),
    }

STANDARD_RUNTIME: dict[str, Any] = {
    "name": "L4",
    "vram_gb": 24,
    "role": "default_standard_shard_and_local_webjudge_7b",
    "rationale": (
        "NVIDIA L4 (24GB VRAM) is the default standard shard runtime and the "
        "default local WebJudge-7B execution runtime; it is sufficient for "
        "quantized WebJudge-7B and Mind2Web 2 / Online-Mind2Web shards without "
        "reserving scarce A100/H100 capacity."
    ),
    "fallbacks": [
        {
            "name": "A100-40GB",
            "vram_gb": 40,
            "role": "upper_fallback",
            "rationale": (
                "Upper fallback when L4 is unavailable or a shard needs more "
                "VRAM/throughput; also usable for special development."
            ),
        },
        {
            "name": "A100-80GB",
            "vram_gb": 80,
            "role": "upper_fallback",
            "rationale": (
                "Upper fallback for larger local models or special development; "
                "not the default standard shard runtime."
            ),
        },
        {
            "name": "Pro+ H100",
            "vram_gb": 80,
            "role": "upper_fallback_30b_local_coding_model_special_development_only",
            "rationale": (
                "Colab Pro+ H100 upper fallback for 30B local coding-model "
                "serving or special development only; not required for standard "
                "shards or local WebJudge-7B evaluation."
            ),
        },
    ],
}


def standard_runtime_recommendation() -> dict[str, Any]:
    """Return a fresh copy of the default L4 standard-runtime policy."""
    import copy

    return copy.deepcopy(STANDARD_RUNTIME)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ram_gb() -> float | None:
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return round(pages * page_size / (1024**3), 2)
    except (AttributeError, OSError, ValueError):
        pass
    if os.name == "nt":
        try:
            import ctypes

            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatusEx()
            status.dwLength = ctypes.sizeof(MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return round(status.ullTotalPhys / (1024**3), 2)
        except (ImportError, AttributeError, OSError, ValueError):
            pass
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return round(kb / (1024**2), 2)
    return None


def _disk_gb(path: Path) -> float | None:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return round(usage.free / (1024**3), 2)


def _gpu_info() -> list[dict[str, Any]]:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return []
    try:
        completed = subprocess.run(
            [
                executable,
                "--query-gpu=name,memory.total,compute_cap",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            shell=False,
        )
        if completed.returncode != 0:
            completed = subprocess.run(
                [
                    executable,
                    "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                shell=False,
            )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if completed.returncode != 0:
        return []
    gpus = []
    for line in completed.stdout.splitlines():
        if not line.strip():
            continue
        parts = [part.strip() for part in line.split(",")]
        name = parts[0] if parts else "unknown"
        memory_mib = None
        if len(parts) > 1:
            try:
                memory_mib = int(float(parts[1]))
            except ValueError:
                memory_mib = None
        compute_cap = None
        if len(parts) > 2 and parts[2]:
            try:
                compute_cap = float(parts[2])
            except ValueError:
                compute_cap = None
        gpus.append(
            {
                "name": name,
                "memory_mib": memory_mib,
                "compute_cap": compute_cap,
            }
        )
    return gpus


def precision_for_compute_cap(compute_cap: float | None) -> str:
    """Checklist §3.1: T4 (sm_75) has no Candle BF16 kernels; sm_80+ may use BF16.

    L4 is sm_89, so the default standard runtime uses BF16.  A100 (sm_80)
    and H100 (sm_90) upper fallbacks also support BF16.
    """
    if compute_cap is None:
        return "unknown"
    if compute_cap >= 8.0:
        return "bf16"
    return "fp16_f32_q8"


def storage_mount_mode(workdir: Path | str | None = None) -> str:
    """A workdir on /content/drive is FUSE (fuse_direct); anything else is local."""
    if workdir is None:
        return "local_nvme_staged"
    text = str(workdir).replace("\\", "/")
    if "/content/drive" in text:
        return "fuse_direct"
    return "local_nvme_staged"


def collect_preflight(
    *,
    env: dict[str, str] | None = None,
    workdir: Path | str | None = None,
) -> dict[str, Any]:
    environment = env if env is not None else os.environ
    root = Path(workdir) if workdir is not None else REPO_ROOT
    is_colab = bool(environment.get("COLAB_RELEASE_TAG")) or Path("/content").is_dir()
    gpus = _gpu_info()
    return {
        "schema": "colab_preflight_v1",
        "created_at": _now(),
        "is_colab": is_colab,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram_gb": _ram_gb(),
        "disk_free_gb": _disk_gb(root),
        "workdir": str(root),
        "gpu": gpus,
        "gpu_backends": detect_gpu_backends(),
        "runtime_profile": {
            "os": platform.platform(),
            "gpu_name": gpus[0]["name"] if gpus else None,
            "compute_cap": gpus[0].get("compute_cap") if gpus else None,
            "vram_mib": gpus[0].get("memory_mib") if gpus else None,
            "storage_mount_mode": storage_mount_mode(root),
            "phase_shutdown_verified": False,
            "recommended_standard_runtime": "NVIDIA L4 (24GB VRAM)",
        },
        "precision_policy": {
            "recommended": precision_for_compute_cap(
                gpus[0].get("compute_cap") if gpus else None
            ),
            "rule": (
                "sm_75 -> fp16_f32_q8 (no BF16 kernels); "
                "sm_80+ (incl. L4 sm_89, A100 sm_80, H100 sm_90) -> bf16"
            ),
            "standard_runtime": "L4",
            "standard_runtime_precision": "bf16",
        },
        "secrets_present": {
            name: bool(environment.get(name)) for name in SECRET_NAMES
        },
        "online_mind2web_readiness": online_clean_egress_readiness(env=environment),
        "notes": [
            "secret values are never recorded",
            "NVIDIA L4 (24GB VRAM) is the default standard shard and local WebJudge-7B execution runtime",
            "A100-40GB, A100-80GB, and Pro+ H100 are upper fallbacks for 30B local coding-model serving or special development only",
            "H100/Colab Pro is not guaranteed; use measured values",
        ],
    }


def recommend_runtime(preflight: dict[str, Any]) -> dict[str, Any]:
    """Translate measured resources into safe worker/mode recommendations.

    The runtime recommendation is always explicit: NVIDIA L4 (24GB VRAM) is
    the default standard shard / local WebJudge-7B execution runtime, with
    A100-40GB, A100-80GB and Pro+ H100 as ordered upper fallbacks for 30B
    local coding-model serving or special development only.
    """
    cpu = int(preflight.get("cpu_count") or 1)
    ram = float(preflight.get("ram_gb") or 0.0)
    disk = float(preflight.get("disk_free_gb") or 0.0)
    gpus = preflight.get("gpu") or []
    local_vlm = any(
        (gpu.get("memory_mib") or 0) >= 22000
        or any(
            token in str(gpu.get("name", "")).lower()
            for token in ("l4", "a100", "h100", "a10g", "v100")
        )
        for gpu in gpus
    )
    mind2web2_ok = ram >= 8 and disk >= 25
    online_ok = ram >= 16 and disk >= 30
    online_workers = 0
    if online_ok:
        online_workers = max(1, min(8, cpu // 2, int(ram // 4)))
    standard = standard_runtime_recommendation()
    measured_gpus = [
        {
            "name": gpu.get("name"),
            "memory_mib": gpu.get("memory_mib"),
            "compute_cap": gpu.get("compute_cap"),
        }
        for gpu in gpus
    ]
    standard["measured_gpus"] = measured_gpus
    return {
        "mind2web2": {
            "feasible": mind2web2_ok,
            "recommended_workers": 1 if mind2web2_ok else 0,
            "note": "official judge can use API; local GPU is optional",
        },
        "online-mind2web": {
            "feasible": online_ok,
            "recommended_workers": online_workers,
            "note": (
                "start with 1-2 workers; clean IP/live web is a separate gate"
                if online_ok
                else "needs >=16GB RAM and >=30GB free disk"
            ),
        },
        "local_vlm_judge_possible": local_vlm,
        "local_webjudge_7b_possible": local_vlm,
        "standard_runtime": standard,
        "recommended_runtime": standard,
        "runtime_precision": {
            "standard_runtime": "L4",
            "recommended": "bf16",
            "rule": "L4 sm_89 supports BF16; T4 sm_75 falls back to fp16_f32_q8",
        },
        "official_score_note": (
            "resource feasibility only; gated access, API keys and official "
            "scorer completion are still required"
        ),
    }


def write_preflight(
    path: Path | str,
    *,
    env: dict[str, str] | None = None,
    workdir: Path | str | None = None,
) -> dict[str, Any]:
    report = collect_preflight(env=env, workdir=workdir)
    report["recommendation"] = recommend_runtime(report)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report
