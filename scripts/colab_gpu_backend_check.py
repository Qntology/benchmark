#!/usr/bin/env python3
"""Verify candle-rocm-vulkan CUDA/ROCm/Vulkan from Python on Linux/Colab."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.gpu_backend import (  # noqa: E402
    CANDLE_REPO_DEFAULT,
    GPU_LEDGER,
    detect_gpu_backends,
    run_candle_accel_check,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candle-repo", type=Path, default=CANDLE_REPO_DEFAULT)
    parser.add_argument(
        "--backend", default="auto", choices=["auto", "cpu", "cuda", "rocm", "vulkan"]
    )
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--iters", type=int, default=10)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--no-verify", action="store_true")
    parser.add_argument(
        "--require-gpu",
        action="store_true",
        help="fail unless a verified CUDA/ROCm/Vulkan device was used",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="run cargo build --release -p candle-accel-ffi first",
    )
    parser.add_argument(
        "--features",
        default=None,
        help="cargo features; default: detected CUDA/ROCm/Vulkan set",
    )
    parser.add_argument("--output", type=Path, default=GPU_LEDGER)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    detection = detect_gpu_backends()
    features = args.features
    if args.build and features is None:
        features = ",".join(detection["recommended_features"])
        features = features or None
    report = run_candle_accel_check(
        args.candle_repo,
        backend=args.backend,
        size=args.size,
        iters=args.iters,
        warmup=args.warmup,
        verify=not args.no_verify,
        build=args.build,
        features=features,
        output_path=args.output,
        require_gpu=args.require_gpu,
    )
    summary = {
        "ok": report["ok"],
        "gpu_verified": report["gpu_verified"],
        "correctness_verified": report.get("correctness_verified"),
        "detection": detection,
        "build": report["build"],
        "benchmark": report.get("benchmark"),
        "error": report.get("error"),
        "output": str(args.output),
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"ok={report['ok']} gpu_verified={report['gpu_verified']} "
            f"correctness={report.get('correctness_verified')} "
            f"features={detection['recommended_features']} output={args.output}"
        )
        if report.get("benchmark", {}).get("result"):
            result = report["benchmark"]["result"]
            print(
                f"backend={result.get('backend')} "
                f"gflops={result.get('gflops')} "
                f"ms/iter={result.get('elapsed_ms_per_iter')} "
                f"max_abs_err={result.get('max_abs_err')}"
            )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())