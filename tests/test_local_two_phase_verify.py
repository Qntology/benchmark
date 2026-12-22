"""Local two-phase verification helper tests (plan mode and stats gate)."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_local_two_phase_verify.py"


def load_script_module():
    spec = importlib.util.spec_from_file_location(
        "run_local_two_phase_verify", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class LocalTwoPhaseVerify(unittest.TestCase):
    def test_plan_mode_starts_no_processes(self):
        module = load_script_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = root / "adapter.exe"
            adapter.write_bytes(b"fake adapter binary; cuda feature is not enabled")
            model_dir = root / "model"
            model_dir.mkdir()
            with mock.patch.object(
                module.subprocess,
                "run",
                side_effect=AssertionError("subprocess.run called in plan mode"),
            ), mock.patch.object(
                module.subprocess,
                "Popen",
                side_effect=AssertionError("subprocess.Popen called in plan mode"),
            ):
                report = module.build_plan(adapter=adapter, model_dir=model_dir)
        self.assertEqual(report["mode"], "plan")
        self.assertFalse(report["executed"])
        self.assertIsNone(report["ok"])
        phase_a = report["phase_a"]
        self.assertFalse(phase_a["executed"])
        self.assertEqual(
            phase_a["planned"]["planned_mode"], "deterministic_768_fallback"
        )
        self.assertTrue(phase_a["planned"]["deterministic_fallback"])
        self.assertFalse(phase_a["gpu_proof"])
        self.assertFalse(phase_a["cpu_inference_claim"])
        self.assertEqual(phase_a["processes_started"], [])
        self.assertFalse(report["phase_b"]["executed"])
        self.assertEqual(report["phase_b"]["processes_started"], [])

    def test_stats_gate_exercise_promotes_and_checks_all_gates(self):
        module = load_script_module()
        result = module.exercise_stats_gate()
        self.assertTrue(result["ok"])
        rg = result["rogan_gladen"]
        self.assertAlmostEqual(rg["pi_hat"], (0.6 + 0.8 - 1.0) / (0.9 + 0.8 - 1.0))
        self.assertAlmostEqual(rg["youden_j"], 0.7)
        self.assertTrue(rg["passes_youden_gate"])
        bootstrap = result["rubric_leaf_cluster_paired_bootstrap"]
        self.assertEqual(bootstrap["clusters"], 8)
        self.assertGreater(bootstrap["mean_diff"], 0.0)
        self.assertGreater(bootstrap["ci_low"], 0.0)
        self.assertLess(bootstrap["ci_low"], bootstrap["ci_high"])
        self.assertTrue(result["holm_bonferroni"]["all_reject"])
        self.assertTrue(result["statistical_gate"]["promoted"])
        self.assertTrue(result["statistical_gate"]["pipeline_promoted"])


if __name__ == "__main__":
    unittest.main()
