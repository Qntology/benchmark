"""Colab preflight is capability reporting, never a score."""

import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.preflight import (  # noqa: E402
    collect_preflight,
    precision_for_compute_cap,
    recommend_runtime,
    standard_runtime_recommendation,
    storage_mount_mode,
    write_preflight,
)


class ColabPreflight(unittest.TestCase):
    def test_collect_does_not_leak_secret_values(self):
        report = collect_preflight(
            env={"HF_TOKEN": "hf_secret_value", "OPENAI_API_KEY": "sk-secret"},
            workdir=ROOT,
        )
        self.assertEqual(report["schema"], "colab_preflight_v1")
        self.assertTrue(report["secrets_present"]["HF_TOKEN"])
        self.assertTrue(report["secrets_present"]["OPENAI_API_KEY"])
        serialized = json.dumps(report)
        self.assertNotIn("hf_secret_value", serialized)
        self.assertNotIn("sk-secret", serialized)
        self.assertIn("cpu_count", report)
        self.assertIn("disk_free_gb", report)
        self.assertIn("runtime_profile", report)
        self.assertIn("precision_policy", report)

    def test_compute_capability_precision_policy(self):
        self.assertEqual(precision_for_compute_cap(7.5), "fp16_f32_q8")
        self.assertEqual(precision_for_compute_cap(8.0), "bf16")
        self.assertEqual(precision_for_compute_cap(9.0), "bf16")
        self.assertEqual(precision_for_compute_cap(None), "unknown")
        self.assertEqual(storage_mount_mode("/content/drive/MyDrive/x"), "fuse_direct")
        self.assertEqual(storage_mount_mode("/content/work"), "local_nvme_staged")

    def test_write_preflight(self):
        workdir = ROOT / "ledger" / "evidence" / "_test_colab_preflight"
        shutil.rmtree(workdir, ignore_errors=True)
        workdir.mkdir(parents=True, exist_ok=True)
        try:
            path = workdir / "preflight.json"
            report = write_preflight(path, env={}, workdir=ROOT)
            self.assertTrue(path.is_file())
            self.assertIn("recommendation", report)
            self.assertFalse(report["secrets_present"]["HF_TOKEN"])
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def test_h100_recommendation(self):
        report = {
            "cpu_count": 16,
            "ram_gb": 64.0,
            "disk_free_gb": 200.0,
            "gpu": [{"name": "NVIDIA H100 80GB HBM3", "memory_mib": 81920}],
        }
        recommendation = recommend_runtime(report)
        self.assertTrue(recommendation["mind2web2"]["feasible"])
        self.assertTrue(recommendation["online-mind2web"]["feasible"])
        self.assertEqual(recommendation["online-mind2web"]["recommended_workers"], 8)
        self.assertTrue(recommendation["local_vlm_judge_possible"])

    def test_small_runtime_is_not_online_feasible(self):
        recommendation = recommend_runtime(
            {"cpu_count": 2, "ram_gb": 8.0, "disk_free_gb": 20.0, "gpu": []}
        )
        self.assertFalse(recommendation["online-mind2web"]["feasible"])
        self.assertEqual(recommendation["online-mind2web"]["recommended_workers"], 0)
        self.assertFalse(recommendation["local_vlm_judge_possible"])

    def test_l4_is_default_standard_runtime_with_ordered_fallbacks(self):
        recommendation = recommend_runtime(
            {
                "cpu_count": 8,
                "ram_gb": 32.0,
                "disk_free_gb": 100.0,
                "gpu": [
                    {
                        "name": "NVIDIA L4",
                        "memory_mib": 23034,
                        "compute_cap": 8.9,
                    }
                ],
            }
        )
        for key in ("standard_runtime", "recommended_runtime"):
            runtime = recommendation[key]
            self.assertEqual(runtime["name"], "L4")
            self.assertEqual(runtime["vram_gb"], 24)
            self.assertTrue(runtime["rationale"])
            self.assertEqual(
                [item["name"] for item in runtime["fallbacks"]],
                ["A100-40GB", "A100-80GB", "Pro+ H100"],
            )
            roles = " ".join(item["role"] for item in runtime["fallbacks"])
            self.assertIn("upper_fallback", roles)
        self.assertIn("30B", recommendation["standard_runtime"]["fallbacks"][-1]["rationale"])
        self.assertIn("special development", recommendation["standard_runtime"]["fallbacks"][-1]["rationale"])
        # L4 reports ~23034 MiB (24GB class); it must support local WebJudge-7B.
        self.assertTrue(recommendation["local_vlm_judge_possible"])
        self.assertTrue(recommendation["local_webjudge_7b_possible"])
        self.assertEqual(recommendation["runtime_precision"]["standard_runtime"], "L4")
        self.assertEqual(recommendation["runtime_precision"]["recommended"], "bf16")

    def test_standard_runtime_recommendation_is_explicit_even_without_gpu(self):
        runtime = standard_runtime_recommendation()
        self.assertEqual(runtime["name"], "L4")
        self.assertEqual(runtime["vram_gb"], 24)
        self.assertEqual(
            [item["name"] for item in runtime["fallbacks"]],
            ["A100-40GB", "A100-80GB", "Pro+ H100"],
        )

    def test_collect_preflight_notes_and_precision_mention_l4(self):
        report = collect_preflight(env={}, workdir=ROOT)
        notes = " ".join(report["notes"])
        self.assertIn("L4", notes)
        self.assertIn("24GB", notes)
        self.assertIn("A100-40GB", notes)
        self.assertIn("A100-80GB", notes)
        self.assertIn("Pro+ H100", notes)
        self.assertIn("30B", notes)
        self.assertEqual(report["precision_policy"]["standard_runtime"], "L4")
        self.assertEqual(report["precision_policy"]["standard_runtime_precision"], "bf16")
        self.assertIn("L4", report["precision_policy"]["rule"])
        self.assertEqual(report["runtime_profile"]["recommended_standard_runtime"], "NVIDIA L4 (24GB VRAM)")
        # L4 is sm_89 -> BF16; T4 remains fp16_f32_q8.
        self.assertEqual(precision_for_compute_cap(8.9), "bf16")


if __name__ == "__main__":
    unittest.main()
