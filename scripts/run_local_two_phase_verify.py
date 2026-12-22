#!/usr/bin/env python3
"""Safe Windows No-VM two-phase local verification helper.

Default mode is a read-only plan: it never starts a GPU probe or a subprocess.
Pass ``--execute`` to opt in to the two phases:

Phase A
  Run one headless louis-vision Rust sidecar at a time with a temp isolated
  ``PD_DATA_DIR``.  The release adapter is used when present.  A GPU model
  probe is attempted only when the binary was compiled with CUDA support, the
  local EmbeddingGemma model directory exists, and a GPU is visible.  Otherwise
  the adapter runs the explicit ``deterministic_768`` fallback and the report
  records that this is NOT a GPU proof and makes no CPU-inference claim.  Each
  sidecar runs embed/perforate/sandbox probes, then ``cmd_shutdown`` or
  ``bench_shutdown``; process exit and zero residual adapter processes are
  verified before the next sidecar starts.

Phase B
  Run the OpenCode judge wrapper with a fake NDJSON backend via
  ``BENCHLOOP_OPENCODE_BIN`` (valid pass verdict, stale ``OPENCODE_API_KEY``
  stripped, truncated stream rejected), then exercise stats_gate's
  Rogan-Gladen correction, rubric-leaf cluster paired bootstrap, and
  Holm-Bonferroni promotion gate.

No VM/Docker/KVM, no ``--device cpu``, no CPU model inference, no network.
The report is one compact JSON object on stdout.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from benchloop.bridge.louis_vision import LouisVisionBridge  # noqa: E402
from benchloop.stats_gate import (  # noqa: E402
    evaluate_statistical_gate,
    holm_bonferroni,
    judge_calibration,
    paired_bootstrap_ci,
    rogan_gladen_pi_hat,
    statistical_gate,
)

WRAPPER = ROOT / "scripts" / "opencode_judge_wrapper.py"
DEFAULT_ADAPTER = (
    ROOT.parent / "louis-vision" / "target" / "release" / "louis-vision-bench-adapter.exe"
)
DEFAULT_MODEL_DIR = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
ADAPTER_IMAGE = "louis-vision-bench-adapter.exe"
CUDA_DISABLED_MARKER = b"cuda feature is not enabled"
MODEL_ENV_KEYS = (
    "BENCH_LOUIS_VISION_MODEL",
    "BENCH_LOGIS_CENTER_MODEL",
    "PD_MODEL_DIR",
    "LV_DEVICE",
    "LV_GPU",
)

FAKE_BACKEND_SOURCE = """\
import json
import os
import sys

mode = os.environ.get("BENCHLOOP_FAKE_NDJSON_MODE", "pass")
prompt = sys.stdin.read()
key_present = "OPENCODE_API_KEY" in os.environ
evidence = "api_key_absent" if not key_present else "api_key_present"
evidence += ";prompt_seen=1" if prompt.strip() else ";prompt_seen=0"
verdict = {"verdict": "pass", "score": 1.0, "evidence": evidence}


def emit(payload):
    print(json.dumps(payload), flush=True)


if mode == "truncated":
    emit({"type": "text", "part": {"text": json.dumps(verdict)}})
else:
    emit({"type": "text", "part": {"text": json.dumps(verdict)}})
    emit({"type": "step_finish"})
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _file_contains(path: Path, needle: bytes, chunk_size: int = 1 << 20) -> bool:
    overlap = max(len(needle) - 1, 0)
    tail = b""
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                return False
            data = tail + chunk
            if needle in data:
                return True
            tail = data[-overlap:] if overlap else b""


def inspect_adapter(adapter: Path) -> dict[str, Any]:
    if not adapter.is_file():
        return {
            "exists": False,
            "path": str(adapter),
            "cuda_feature_compiled": False,
            "cuda_disabled_marker": False,
            "size_bytes": 0,
        }
    marker = _file_contains(adapter, CUDA_DISABLED_MARKER)
    return {
        "exists": True,
        "path": str(adapter),
        "cuda_feature_compiled": not marker,
        "cuda_disabled_marker": marker,
        "size_bytes": adapter.stat().st_size,
    }


def _detect_gpu_hardware() -> dict[str, Any]:
    executable = "nvidia-smi.exe" if os.name == "nt" else "nvidia-smi"
    try:
        completed = subprocess.run(
            [
                executable,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}
    if completed.returncode != 0:
        return {
            "available": False,
            "error": (completed.stderr or completed.stdout).strip()[-300:],
        }
    lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    if not lines:
        return {"available": False, "error": "nvidia-smi returned no GPU rows"}
    parts = [part.strip() for part in lines[0].split(",")]
    return {
        "available": True,
        "name": parts[0] if parts else None,
        "memory": parts[1] if len(parts) > 1 else None,
        "driver": parts[2] if len(parts) > 2 else None,
    }


def _list_processes_by_image(image: str) -> list[int]:
    if os.name == "nt":
        completed = subprocess.run(
            [
                "tasklist",
                "/FI",
                f"IMAGENAME eq {image}",
                "/FO",
                "CSV",
                "/NH",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"tasklist failed: {(completed.stderr or completed.stdout).strip()[:300]}"
            )
        pids: list[int] = []
        for row in csv.reader(io.StringIO(completed.stdout)):
            if len(row) >= 2 and row[0].strip().lower() == image.lower():
                try:
                    pids.append(int(row[1]))
                except ValueError:
                    continue
        return pids
    completed = subprocess.run(
        ["pgrep", "-x", image],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if completed.returncode not in (0, 1):
        raise RuntimeError(
            f"pgrep failed: {(completed.stderr or completed.stdout).strip()[:300]}"
        )
    return [int(token) for token in completed.stdout.split() if token.isdigit()]


def _process_snapshot(image: str) -> dict[str, Any]:
    try:
        pids = _list_processes_by_image(image)
    except Exception as exc:
        return {
            "image": image,
            "pids": [],
            "count": None,
            "error": f"{type(exc).__name__}: {exc}",
        }
    return {"image": image, "pids": pids, "count": len(pids)}


def _build_phase_a_plan(adapter: Path, model_dir: Path) -> dict[str, Any]:
    static = inspect_adapter(adapter)
    model_dir_exists = model_dir.is_dir()
    gpu_mode_possible = bool(
        static["exists"] and static["cuda_feature_compiled"] and model_dir_exists
    )
    fallback_reason: str | None = None
    if not static["exists"]:
        fallback_reason = "louis-vision release adapter binary is missing"
    elif not static["cuda_feature_compiled"]:
        fallback_reason = (
            "louis-vision-bench-adapter.exe was compiled without the cuda feature "
            "(lv-core default features only); LV_DEVICE=cuda would fall back to CPU "
            "via device_from_env_or_cpu, so deterministic_768 fallback is used and "
            "no CPU model inference is attempted"
        )
    elif not model_dir_exists:
        fallback_reason = f"model directory missing: {model_dir}"
    if gpu_mode_possible:
        planned_mode = "gpu_model_probe"
    else:
        planned_mode = "deterministic_768_fallback"
    return {
        "adapter": str(adapter),
        "adapter_exists": static["exists"],
        "adapter_size_bytes": static["size_bytes"],
        "cuda_feature_compiled": static["cuda_feature_compiled"],
        "cuda_disabled_marker_present": static["cuda_disabled_marker"],
        "model_dir": str(model_dir),
        "model_dir_exists": model_dir_exists,
        "planned_mode": planned_mode,
        "planned_model_env": (
            {"BENCH_LOUIS_VISION_MODEL": str(model_dir)} if gpu_mode_possible else None
        ),
        "planned_device_env": (
            {"LV_DEVICE": "cuda", "LV_GPU": "0"} if gpu_mode_possible else None
        ),
        "deterministic_fallback": not gpu_mode_possible,
        "gpu_proof_expected": gpu_mode_possible,
        "fallback_reason": fallback_reason,
        "pd_data_dir_isolated": True,
        "sidecar_concurrency": "one_at_a_time",
        "probe_commands": [
            "bench_capabilities",
            "bench_embed_text",
            "bench_perforate_text",
            "bench_sandbox_step",
            "cmd_shutdown",
            "bench_shutdown",
        ],
        "processes_started_in_plan_mode": [],
    }


def _prepare_adapter_env(
    base_env: dict[str, str],
    data_dir: Path,
    *,
    use_gpu_model: bool,
    model_dir: Path,
) -> dict[str, str]:
    env = dict(base_env)
    for key in MODEL_ENV_KEYS:
        env.pop(key, None)
    env["PD_DATA_DIR"] = str(data_dir)
    env["PD_SANDBOX_DATA_DIR"] = str(data_dir)
    if use_gpu_model:
        env["BENCH_LOUIS_VISION_MODEL"] = str(model_dir)
        env["LV_DEVICE"] = "cuda"
        env["LV_GPU"] = "0"
    return env


def _run_sidecar_probe(
    adapter: Path,
    env: dict[str, str],
    shutdown_command: str,
    *,
    use_gpu_model: bool,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    started = time.monotonic()
    before = _process_snapshot(ADAPTER_IMAGE)
    report: dict[str, Any] = {
        "shutdown_command": shutdown_command,
        "ok": False,
        "backend": None,
        "embed_dim": None,
        "embed_l2_norm": None,
        "embed_space_tag": None,
        "embed_mode": None,
        "perforate_ok": False,
        "sandbox_ok": False,
        "sandbox_state_hash": None,
        "sandbox_success": None,
        "shutdown_status": None,
        "released_resident_state": None,
        "process_pid": None,
        "process_exited": False,
        "exit_code": None,
        "processes_before": before,
        "processes_after": None,
    }
    if before.get("count") != 0:
        report["error"] = (
            "refusing to start sidecar: adapter process already running or "
            f"process listing failed: {before}"
        )
        report["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
        return report

    bridge = LouisVisionBridge(
        binary=adapter, env=env, default_timeout=timeout_s
    )
    try:
        bridge.start()
        proc = bridge._proc
        if proc is None:
            raise RuntimeError("sidecar process failed to start")
        report["process_pid"] = proc.pid
        capabilities = bridge.capabilities(timeout=timeout_s)
        if not capabilities.get("ok"):
            raise RuntimeError(f"bench_capabilities failed: {capabilities.get('error')}")
        caps = capabilities.get("result") or {}
        if caps.get("project") != "louis-vision":
            raise RuntimeError(f"unexpected adapter project: {caps.get('project')!r}")
        commands = {item.get("cmd") for item in caps.get("commands", [])}
        if not {"cmd_shutdown", "bench_shutdown"} <= commands:
            raise RuntimeError(f"missing shutdown commands in capabilities: {commands}")

        embedded = bridge.embed_text(
            "local two-phase verify", "document", timeout=timeout_s
        )
        if not embedded.get("ok"):
            raise RuntimeError(f"bench_embed_text failed: {embedded.get('error')}")
        embed_result = embedded.get("result") or {}
        backend = embed_result.get("backend")
        expected_backend = "gemma" if use_gpu_model else "deterministic_768"
        if backend != expected_backend:
            raise RuntimeError(
                f"unexpected embed backend {backend!r}; expected {expected_backend!r}"
            )
        if embed_result.get("dim") != 768:
            raise RuntimeError(f"unexpected embed dim: {embed_result.get('dim')!r}")
        report.update(
            {
                "backend": backend,
                "embed_dim": embed_result.get("dim"),
                "embed_l2_norm": round(float(embed_result.get("l2_norm", 0.0)), 6),
                "embed_space_tag": embed_result.get("embed_space_tag"),
                "embed_mode": embed_result.get("embed_mode"),
            }
        )

        perforated = bridge.perforate_text(
            "short text for two-phase verification", 0.65, timeout=timeout_s
        )
        if not perforated.get("ok"):
            raise RuntimeError(f"bench_perforate_text failed: {perforated.get('error')}")
        report["perforate_ok"] = isinstance((perforated.get("result") or {}).get("text"), str)

        sandbox = bridge.sandbox_step(
            seed=20261222, size=64, ticks=1, timeout=timeout_s
        )
        if not sandbox.get("ok"):
            raise RuntimeError(f"bench_sandbox_step failed: {sandbox.get('error')}")
        sandbox_result = sandbox.get("result") or {}
        state_hash = str(sandbox_result.get("state_hash") or "")
        if (
            sandbox_result.get("profile") != "minecraft_like"
            or sandbox_result.get("success") is not True
            or len(state_hash) != 64
            or not isinstance(sandbox_result.get("observation"), dict)
            or not isinstance(sandbox_result.get("oracle"), dict)
        ):
            raise RuntimeError("bench_sandbox_step returned an unexpected contract shape")
        report.update(
            {
                "sandbox_ok": True,
                "sandbox_state_hash": state_hash,
                "sandbox_success": sandbox_result.get("success"),
            }
        )

        if shutdown_command == "cmd_shutdown":
            shutdown = bridge.shutdown(timeout=timeout_s)
        elif shutdown_command == "bench_shutdown":
            shutdown = bridge.bench_shutdown(timeout=timeout_s)
        else:  # pragma: no cover - internal misuse
            raise ValueError(f"unsupported shutdown command: {shutdown_command}")
        if not shutdown.get("ok"):
            raise RuntimeError(f"{shutdown_command} failed: {shutdown.get('error')}")
        shutdown_result = shutdown.get("result") or {}
        report["shutdown_status"] = shutdown_result.get("status")
        report["released_resident_state"] = shutdown_result.get("released_resident_state")

        try:
            exit_code = proc.wait(timeout=15.0)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"adapter process did not exit after {shutdown_command}"
            ) from exc
        report["exit_code"] = exit_code
        report["process_exited"] = proc.poll() is not None
        bridge.close()
        after = _process_snapshot(ADAPTER_IMAGE)
        report["processes_after"] = after
        report["ok"] = bool(
            report["perforate_ok"]
            and report["sandbox_ok"]
            and report["process_exited"]
            and exit_code == 0
            and report["shutdown_status"] == "shutdown"
            and after.get("count") == 0
        )
        if not report["ok"]:
            report["error"] = (
                "probe contract or shutdown barrier failed: "
                f"exit_code={exit_code} processes_after={after}"
            )
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        try:
            bridge.close()
        except Exception:
            pass
        report["processes_after"] = _process_snapshot(ADAPTER_IMAGE)
        proc = getattr(bridge, "_proc", None)
        report["process_exited"] = proc is None
        report["ok"] = False
    report["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
    return report


def run_phase_a(
    *,
    execute: bool,
    adapter: Path,
    model_dir: Path,
) -> dict[str, Any]:
    plan = _build_phase_a_plan(adapter, model_dir)
    if not execute:
        return {
            "name": "rust_sidecar_gpu_or_deterministic_fallback",
            "executed": False,
            "ok": None,
            "planned": plan,
            "gpu_proof": False,
            "deterministic_fallback": plan["deterministic_fallback"],
            "cpu_inference_claim": False,
            "processes_started": [],
            "notes": [
                "plan mode: no GPU probe, adapter sidecar, tasklist, or nvidia-smi process was started"
            ],
        }

    blockers: list[str] = []
    notes: list[str] = []
    if not plan["adapter_exists"]:
        blockers.append(f"Phase A adapter missing: {adapter}")
        return {
            "name": "rust_sidecar_gpu_or_deterministic_fallback",
            "executed": True,
            "ok": False,
            "planned": plan,
            "gpu_proof": False,
            "deterministic_fallback": True,
            "cpu_inference_claim": False,
            "probes": [],
            "blockers": blockers,
            "notes": notes,
        }

    gpu_hardware = _detect_gpu_hardware()
    use_gpu_model = bool(
        plan["cuda_feature_compiled"]
        and plan["model_dir_exists"]
        and gpu_hardware.get("available")
    )
    mode = "gpu_model_probe" if use_gpu_model else "deterministic_768_fallback"
    fallback_reason = None
    if not use_gpu_model:
        if not plan["cuda_feature_compiled"]:
            fallback_reason = plan["fallback_reason"]
        elif not plan["model_dir_exists"]:
            fallback_reason = plan["fallback_reason"]
        elif not gpu_hardware.get("available"):
            fallback_reason = (
                "no GPU detected by nvidia-smi: "
                f"{gpu_hardware.get('error') or 'unavailable'}"
            )
        else:
            fallback_reason = "GPU model probe unavailable"
    else:
        notes.append(
            "GPU model probe configured with BENCH_LOUIS_VISION_MODEL and "
            "LV_DEVICE=cuda (LV_GPU=0)"
        )

    probes: list[dict[str, Any]] = []
    pd_data_dir_cleaned = False
    with tempfile.TemporaryDirectory(prefix="benchloop-two-phase-") as tmp:
        root = Path(tmp)
        data_dir = root / "pd_data"
        data_dir.mkdir(parents=True, exist_ok=True)
        env = _prepare_adapter_env(
            os.environ,
            data_dir,
            use_gpu_model=use_gpu_model,
            model_dir=model_dir,
        )
        for shutdown_command in ("cmd_shutdown", "bench_shutdown"):
            probe = _run_sidecar_probe(
                adapter,
                env,
                shutdown_command,
                use_gpu_model=use_gpu_model,
            )
            probe["pd_data_dir_isolated"] = True
            probe["pd_data_dir_existed_during_probe"] = data_dir.is_dir()
            probes.append(probe)
            if not probe["ok"]:
                blockers.append(
                    f"Phase A {shutdown_command} probe failed: "
                    f"{probe.get('error') or 'unknown failure'}"
                )
                break
    pd_data_dir_cleaned = not data_dir.exists()
    notes.append(
        "PD_DATA_DIR/PD_SANDBOX_DATA_DIR pointed at a temporary isolated directory "
        "that was removed after Phase A"
    )
    if mode == "deterministic_768_fallback":
        notes.append(
            "deterministic_768 fallback used; this is NOT a GPU proof and makes "
            "no CPU-inference claim"
        )
        if fallback_reason:
            notes.append(f"fallback reason: {fallback_reason}")
    if len(probes) != 2:
        blockers.append("Phase A did not complete both shutdown command probes")

    gpu_proof = bool(
        use_gpu_model
        and probes
        and all(probe.get("ok") and probe.get("backend") == "gemma" for probe in probes)
    )
    if use_gpu_model and not gpu_proof:
        blockers.append("GPU model probe was attempted but did not prove gemma GPU execution")
    ok = bool(
        not blockers
        and len(probes) == 2
        and all(probe.get("ok") for probe in probes)
        and all((probe.get("processes_after") or {}).get("count") == 0 for probe in probes)
        and pd_data_dir_cleaned
    )
    return {
        "name": "rust_sidecar_gpu_or_deterministic_fallback",
        "executed": True,
        "ok": ok,
        "planned": plan,
        "mode": mode,
        "gpu_hardware": gpu_hardware,
        "cuda_feature_compiled": plan["cuda_feature_compiled"],
        "gpu_proof": gpu_proof,
        "deterministic_fallback": mode == "deterministic_768_fallback",
        "cpu_inference_claim": False,
        "fallback_reason": fallback_reason,
        "pd_data_dir_isolated": True,
        "pd_data_dir_cleaned": pd_data_dir_cleaned,
        "probes": probes,
        "blockers": blockers,
        "notes": notes,
    }


def _make_fake_backend(directory: Path) -> Path:
    script = directory / "fake_opencode_backend.py"
    script.write_text(FAKE_BACKEND_SOURCE, encoding="utf-8")
    if os.name == "nt":
        launcher = directory / "fake-opencode.cmd"
        launcher.write_text(
            f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n', encoding="utf-8"
        )
    else:
        launcher = directory / "fake-opencode"
        launcher.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8"
        )
        launcher.chmod(
            launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        )
    return launcher


def _run_judge_wrapper_case(
    wrapper: Path, backend: Path, mode: str, timeout_s: float = 30.0
) -> dict[str, Any]:
    env = dict(os.environ)
    env["BENCHLOOP_OPENCODE_BIN"] = str(backend)
    env["BENCHLOOP_OPENCODE_JUDGE_MODEL"] = "fake/local-judge"
    env["BENCHLOOP_JUDGE_TIMEOUT_SEC"] = str(timeout_s)
    env["BENCHLOOP_FAKE_NDJSON_MODE"] = mode
    env["OPENCODE_API_KEY"] = "stale-key-for-two-phase-verify"
    env.pop("BENCHLOOP_CLEAR_STALE_OPENCODE_KEY", None)
    try:
        completed = subprocess.run(
            [sys.executable, str(wrapper)],
            input="local two-phase judge prompt",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout_s,
            shell=False,
        )
    except Exception as exc:
        return {
            "mode": mode,
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
        }
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    payload = None
    parse_error = None
    if len(lines) == 1:
        try:
            payload = json.loads(lines[0])
        except json.JSONDecodeError as exc:
            parse_error = str(exc)
    else:
        parse_error = f"expected exactly one JSON line, got {len(lines)}"
    return {
        "mode": mode,
        "returncode": completed.returncode,
        "stdout_lines": len(lines),
        "payload": payload,
        "parse_error": parse_error,
        "stderr_tail": (completed.stderr or "")[-300:],
    }


def exercise_stats_gate() -> dict[str, Any]:
    observed_rate, tpr, tnr = 0.6, 0.9, 0.8
    n, m_positive, m_negative = 100, 50, 40
    rg = rogan_gladen_pi_hat(
        observed_rate,
        tpr,
        tnr,
        n=n,
        m_positive=m_positive,
        m_negative=m_negative,
    )
    calibration = judge_calibration(
        observed_rate,
        tpr,
        tnr,
        n=n,
        m_positive=m_positive,
        m_negative=m_negative,
    )

    # Rubric-leaf clusters: each cluster is one rubric leaf with multiple
    # judged answers per arm; cluster means are paired and bootstrapped.
    leaf_clusters = [
        ("ad_patent:l1", [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]),
        ("ad_patent:l2", [0.0, 0.0, 1.0], [1.0, 1.0, 1.0]),
        ("ad_patent:l3", [0.0, 1.0, 0.0], [1.0, 1.0, 1.0]),
        ("ad_patent:l4", [0.0, 0.0, 0.0], [1.0, 1.0, 0.0]),
        ("animation_movies:l1", [1.0, 0.0, 0.0], [1.0, 1.0, 1.0]),
        ("animation_movies:l2", [0.0, 0.0, 0.0], [0.0, 1.0, 1.0]),
        ("animation_movies:l3", [0.0, 1.0, 1.0], [1.0, 1.0, 1.0]),
        ("animation_movies:l4", [0.0, 0.0, 1.0], [1.0, 1.0, 1.0]),
    ]
    baseline_cluster_means = [
        sum(baseline) / len(baseline) for _, baseline, _ in leaf_clusters
    ]
    candidate_cluster_means = [
        sum(candidate) / len(candidate) for _, _, candidate in leaf_clusters
    ]
    bootstrap = paired_bootstrap_ci(
        baseline_cluster_means,
        candidate_cluster_means,
        n_boot=1000,
        alpha=0.05,
        seed=20261222,
    )

    p_values = [0.001, 0.02, 0.04]
    holm = holm_bonferroni(p_values, alpha=0.05)
    gate = statistical_gate(
        paired_ci=bootstrap,
        holm=holm,
        pass_k=1.0,
        min_pass_k=0.5,
        calibration=calibration,
        judge_stability={
            "youden_j": calibration["youden_j"],
            "delta_j_ci95": (-0.05, 0.10),
        },
    )
    pipeline = evaluate_statistical_gate(
        {
            "baseline": baseline_cluster_means,
            "candidate": candidate_cluster_means,
            "p_values": p_values,
            "pass_k": 1.0,
            "min_pass_k": 0.5,
            "calibration": {
                "observed_rate": observed_rate,
                "tpr": tpr,
                "tnr": tnr,
                "n": n,
                "m_positive": m_positive,
                "m_negative": m_negative,
            },
            "judge_stability": {
                "youden_j": calibration["youden_j"],
                "delta_j_ci95": (-0.05, 0.10),
            },
            "n_boot": 1000,
            "seed": 20261222,
        }
    )

    expected_pi = (observed_rate + tnr - 1.0) / (tpr + tnr - 1.0)
    ok = bool(
        abs(rg["rogan_gladen_pi_hat"] - expected_pi) < 1e-9
        and abs(calibration["rogan_gladen_pi_hat"] - expected_pi) < 1e-9
        and calibration["passes_youden_gate"]
        and bootstrap["ci_low"] > 0.0
        and all(row["reject"] for row in holm)
        and gate["promoted"]
        and pipeline["statistical_gate"]["promoted"]
    )
    return {
        "ok": ok,
        "rogan_gladen": {
            "observed_rate": observed_rate,
            "tpr": tpr,
            "tnr": tnr,
            "youden_j": rg["youden_j"],
            "pi_hat": rg["rogan_gladen_pi_hat"],
            "se": rg["se"],
            "clipped": rg["clipped"],
            "passes_youden_gate": calibration["passes_youden_gate"],
        },
        "rubric_leaf_cluster_paired_bootstrap": {
            "method": (
                "cluster-level paired percentile bootstrap over rubric-leaf "
                "means via stats_gate.paired_bootstrap_ci"
            ),
            "clusters": len(leaf_clusters),
            "baseline_cluster_means": baseline_cluster_means,
            "candidate_cluster_means": candidate_cluster_means,
            "n_boot": bootstrap["n_boot"],
            "mean_diff": bootstrap["mean_diff"],
            "ci_low": bootstrap["ci_low"],
            "ci_high": bootstrap["ci_high"],
            "alpha": bootstrap["alpha"],
            "seed": bootstrap["seed"],
        },
        "holm_bonferroni": {
            "alpha": 0.05,
            "p_values": p_values,
            "rows": holm,
            "all_reject": all(row["reject"] for row in holm),
        },
        "statistical_gate": {
            "checks": gate["checks"],
            "promoted": gate["promoted"],
            "pipeline_promoted": pipeline["statistical_gate"]["promoted"],
        },
    }


def _build_phase_b_plan() -> dict[str, Any]:
    return {
        "judge_wrapper": str(WRAPPER),
        "judge_wrapper_exists": WRAPPER.is_file(),
        "fake_backend_env": "BENCHLOOP_OPENCODE_BIN",
        "cases": ["pass_verdict", "truncated_stream_rejected", "stale_api_key_stripped"],
        "stats_gate_checks": [
            "rogan_gladen_pi_hat",
            "rubric_leaf_cluster_paired_bootstrap",
            "holm_bonferroni",
            "statistical_gate",
        ],
        "processes_started_in_plan_mode": [],
    }


def run_phase_b(*, execute: bool) -> dict[str, Any]:
    plan = _build_phase_b_plan()
    if not execute:
        return {
            "name": "opencode_wrapper_and_stats_gate",
            "executed": False,
            "ok": None,
            "planned": plan,
            "processes_started": [],
            "notes": [
                "plan mode: judge wrapper and stats_gate were not executed"
            ],
        }

    blockers: list[str] = []
    notes: list[str] = []
    if not WRAPPER.is_file():
        blockers.append(f"OpenCode judge wrapper missing: {WRAPPER}")
        return {
            "name": "opencode_wrapper_and_stats_gate",
            "executed": True,
            "ok": False,
            "judge_wrapper": {},
            "stats_gate": {},
            "blockers": blockers,
            "notes": notes,
        }

    with tempfile.TemporaryDirectory(prefix="benchloop-phase-b-") as tmp:
        backend = _make_fake_backend(Path(tmp))
        success = _run_judge_wrapper_case(WRAPPER, backend, "pass")
        truncated = _run_judge_wrapper_case(WRAPPER, backend, "truncated")

    success_payload = success.get("payload") or {}
    success_ok = bool(
        success.get("returncode") == 0
        and success.get("stdout_lines") == 1
        and success_payload.get("verdict") == "pass"
        and success_payload.get("score") == 1.0
        and "api_key_absent" in str(success_payload.get("evidence", ""))
        and "prompt_seen=1" in str(success_payload.get("evidence", ""))
    )
    truncated_payload = truncated.get("payload") or {}
    truncated_ok = bool(
        truncated.get("returncode") == 1
        and truncated.get("stdout_lines") == 1
        and truncated_payload.get("verdict") == "fail"
        and truncated_payload.get("score") == 0.0
        and truncated_payload.get("evidence")
        == "truncated_stream_missing_step_finish"
    )
    if not success_ok:
        blockers.append(f"judge wrapper success/stale-key check failed: {success}")
    if not truncated_ok:
        blockers.append(f"judge wrapper truncated-stream check failed: {truncated}")

    stats = exercise_stats_gate()
    if not stats.get("ok"):
        blockers.append("stats_gate exercise did not satisfy all promotion checks")

    notes.append(
        "judge wrapper used a fake NDJSON backend via BENCHLOOP_OPENCODE_BIN "
        "(no OpenCode CLI or network required)"
    )
    notes.append(
        "stats_gate exercised with rubric-leaf cluster-level paired bootstrap "
        "using the existing stats_gate.paired_bootstrap_ci API"
    )
    return {
        "name": "opencode_wrapper_and_stats_gate",
        "executed": True,
        "ok": bool(success_ok and truncated_ok and stats.get("ok")),
        "judge_wrapper": {
            "success_pass": success,
            "truncated_rejected": truncated,
            "stale_api_key_stripped": success_ok,
        },
        "stats_gate": stats,
        "blockers": blockers,
        "notes": notes,
    }


def build_plan(
    adapter: Path | None = None, model_dir: Path | None = None
) -> dict[str, Any]:
    adapter = adapter or DEFAULT_ADAPTER
    model_dir = model_dir or DEFAULT_MODEL_DIR
    phase_a = run_phase_a(execute=False, adapter=adapter, model_dir=model_dir)
    phase_b = run_phase_b(execute=False)
    return {
        "schema": "benchloop_local_two_phase_verify_v1",
        "generated_at": _now(),
        "mode": "plan",
        "executed": False,
        "ok": None,
        "phase_a": phase_a,
        "phase_b": phase_b,
        "blockers": [],
        "notes": [
            "plan mode is side-effect free: no GPU, sidecar, tasklist, nvidia-smi, "
            "judge wrapper, or stats_gate process was started; pass --execute to run"
        ],
    }


def run_execute(
    adapter: Path | None = None, model_dir: Path | None = None
) -> dict[str, Any]:
    adapter = adapter or DEFAULT_ADAPTER
    model_dir = model_dir or DEFAULT_MODEL_DIR
    phase_a = run_phase_a(execute=True, adapter=adapter, model_dir=model_dir)
    phase_b = run_phase_b(execute=True)
    blockers = list(phase_a.get("blockers") or []) + list(
        phase_b.get("blockers") or []
    )
    notes = list(phase_a.get("notes") or []) + list(phase_b.get("notes") or [])
    if not phase_a.get("gpu_proof"):
        notes.append(
            "GPU proof: false (Phase A deterministic_768 fallback); no CPU-inference "
            "claim is made"
        )
    return {
        "schema": "benchloop_local_two_phase_verify_v1",
        "generated_at": _now(),
        "mode": "execute",
        "executed": True,
        "ok": bool(phase_a.get("ok") and phase_b.get("ok") and not blockers),
        "phase_a": phase_a,
        "phase_b": phase_b,
        "blockers": blockers,
        "notes": notes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="opt in to starting the Phase A sidecar and Phase B wrapper",
    )
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    args = parser.parse_args(argv)

    report = (
        run_execute(adapter=args.adapter, model_dir=args.model_dir)
        if args.execute
        else build_plan(adapter=args.adapter, model_dir=args.model_dir)
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    if args.execute:
        return 0 if report.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
