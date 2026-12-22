"""candle-rocm-vulkan Python GPU backend integration."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.gpu_backend import (  # noqa: E402
    detect_gpu_backends,
    read_gpu_reports,
    run_candle_accel_check,
)

CANDLE_REPO = ROOT.parent / "candle-rocm-vulkan"


def _library() -> Path:
    if sys.platform == "win32":
        name = "candle_accel_ffi.dll"
    elif sys.platform == "darwin":
        name = "libcandle_accel_ffi.dylib"
    else:
        name = "libcandle_accel_ffi.so"
    return CANDLE_REPO / "target" / "release" / name


class CandleGpuBackend(unittest.TestCase):
    def test_detection_shape(self):
        report = detect_gpu_backends()
        self.assertEqual(report["schema"], "benchmark_gpu_detection_v1")
        for backend in ("cuda", "rocm", "vulkan"):
            self.assertIn(backend, report)
            self.assertIn("available", report[backend])
        self.assertIsInstance(report["recommended_features"], list)

    def test_contract(self):
        contract = json.loads(
            (ROOT / "contracts" / "candle_gpu_backend_v1.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(contract["schema"], "benchmark_candle_gpu_backend_v1")
        self.assertFalse(contract["official"])
        self.assertIsNone(contract["official_score"])
        self.assertIn("cuda", contract["build"])
        self.assertIn("rocm", contract["build"])
        self.assertIn("vulkan", contract["build"])

    def test_colab_notebook_auto_connects_repos(self):
        notebook = json.loads(
            (ROOT / "notebooks" / "05_candle_gpu_backend.ipynb").read_text(
                encoding="utf-8"
            )
        )
        text = "\n".join(
            "".join(cell.get("source", [])) for cell in notebook["cells"]
        )
        self.assertIn("_ensure_repo", text)
        self.assertIn("google.colab", text)
        self.assertIn("Qntology/benchmark.git", text)
        self.assertIn("sungu-che/candle-rocm-vulkan.git", text)
        self.assertIn("CANDLE_REPO", text)

    def test_python_cpu_check(self):
        if not _library().is_file():
            self.skipTest("candle-accel-ffi library not built")
        tmp = Path(tempfile.mkdtemp(prefix="candle-gpu-", dir=ROOT / "ledger"))
        try:
            output = tmp / "reports.jsonl"
            report = run_candle_accel_check(
                CANDLE_REPO,
                backend="cpu",
                size=32,
                iters=2,
                warmup=0,
                output_path=output,
            )
            self.assertTrue(report["ok"], report)
            self.assertTrue(report["correctness_verified"], report)
            self.assertFalse(report["official"])
            self.assertIsNone(report["official_score"])
            self.assertEqual(len(read_gpu_reports(output)), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_python_auto_gpu_check(self):
        if not _library().is_file():
            self.skipTest("candle-accel-ffi library not built")
        report = run_candle_accel_check(
            CANDLE_REPO,
            backend="auto",
            size=32,
            iters=2,
            warmup=0,
        )
        self.assertTrue(report["ok"], report)
        auto_backend = (report.get("info", {}).get("result") or {}).get(
            "auto_backend", "cpu"
        )
        if auto_backend == "cpu":
            self.skipTest("auto selected CPU")
        self.assertTrue(report["gpu_verified"], report)


if __name__ == "__main__":
    unittest.main()