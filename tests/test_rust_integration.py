"""Cross-repo Rust adapter and pin-manifest integration."""

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.logis_center import LogisCenterBridge  # noqa: E402
from benchloop.bridge.louis_vision import LouisVisionBridge  # noqa: E402
from benchloop.bridge.specs import load_adapter_spec, validate_adapter_spec  # noqa: E402
from benchloop.rust_pins import verify_pins  # noqa: E402

MODEL_ENV_VARS = {
    "BENCH_LOUIS_VISION_MODEL",
    "BENCH_LOGIS_CENTER_MODEL",
    "PD_MODEL_DIR",
    "LV_DEVICE",
    "LV_GPU",
}


def deterministic_adapter_env() -> dict[str, str]:
    """Force the documented deterministic_768 fallback (no model inference)."""
    return {key: value for key, value in os.environ.items() if key not in MODEL_ENV_VARS}


class RustIntegration(unittest.TestCase):
    def test_adapter_specs_are_valid_and_implemented(self):
        for project in ("logis-center", "louis-vision"):
            spec = load_adapter_spec(project)
            self.assertEqual(validate_adapter_spec(spec), [], project)
            self.assertEqual(spec["status"], "implemented", project)
            self.assertTrue(spec["commands"])
            self.assertTrue(
                all(cmd["status"].startswith("implemented") for cmd in spec["commands"])
            )
            self.assertEqual(
                set(spec["shutdown_commands"]), {"cmd_shutdown", "bench_shutdown"}
            )
            self.assertEqual(
                set(spec["embed_metadata_fields"]),
                {"embed_space_tag", "embed_mode", "backend"},
            )
            self.assertIn("deterministic_768", spec["fallback"])
        louis = load_adapter_spec("louis-vision")
        self.assertEqual(
            set(louis["model_env"]), {"BENCH_LOUIS_VISION_MODEL", "PD_MODEL_DIR"}
        )
        logis = load_adapter_spec("logis-center")
        self.assertEqual(logis["hybrid_search"]["method"], "hybrid_mrl256_csls_adaptive_scope")
        self.assertTrue(logis["hybrid_search"]["csls"])

    def test_pin_contract_schema(self):
        contract = json.loads(
            (ROOT / "contracts" / "rust_pin_manifest_v1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(contract["schema"], "benchmark_rust_pin_manifest_v1")
        pins = contract["effective_crate_pins"]
        for workspace, entry in pins.items():
            for target, drift in entry.get("drift_commits", {}).items():
                self.assertIsInstance(drift, int, f"{workspace} -> {target}")
                self.assertGreaterEqual(drift, 0, f"{workspace} -> {target}")
        report = verify_pins()
        self.assertTrue(report["ok"], report)
        heads = contract["repo_heads"]
        self.assertEqual(
            set(heads), {"premium-discount", "logis-center", "louis-vision"}
        )
        for name, head in heads.items():
            self.assertEqual(len(head), 40, name)
            self.assertTrue(all(ch in "0123456789abcdef" for ch in head), name)
        self.assertEqual(
            contract["embed_contract"]["model_id"], "google/embeddinggemma-2"
        )
        self.assertEqual(contract["embed_contract"]["dimensions"], 768)
        self.assertEqual(contract["embed_contract"]["mrl_dimensions"], 256)

    def test_logis_center_adapter_round_trip(self):
        binary = ROOT.parent / "logis-center" / "target" / "release" / "logis-center-bench-adapter.exe"
        if not binary.is_file():
            self.skipTest("logis-center adapter not built")
        with LogisCenterBridge(env=deterministic_adapter_env()) as bridge:
            caps = bridge.capabilities()
            self.assertTrue(caps["ok"])
            self.assertEqual(caps["result"]["project"], "logis-center")
            perf = bridge.perforate_text("short text", 0.65)
            self.assertTrue(perf["ok"])
            self.assertEqual(perf["result"]["text"], "short text")
            search = bridge.search_scope("bill of lading vessel", 3)
            self.assertTrue(search["ok"])
            self.assertTrue(search["result"]["results"])
            self.assertEqual(
                search["result"]["method"], "hybrid_mrl256_csls_adaptive_scope"
            )
            self.assertEqual(search["result"]["backend"], "deterministic_768")
            self.assertTrue(search["result"]["csls"])
            self.assertEqual(
                search["result"]["scope_boost"], "AdaptiveScopeBoost::CHECKPOINT_L1"
            )
            self.assertTrue(search["result"]["indexing_leaf_label"])
            custom = bridge.search_scope(
                "alpha beta",
                2,
                documents=[
                    {"id": "d1", "text": "alpha beta gamma"},
                    {"id": "d2", "text": "delta epsilon"},
                ],
            )
            self.assertTrue(custom["ok"])
            self.assertEqual(custom["result"]["corpus_size"], 2)
            pug = bridge.pug_extract("<html><body><p>Hello world</p></body></html>")
            self.assertTrue(pug["ok"])
            self.assertIn("pug", pug["result"])
            self.assertGreater(pug["result"]["html_chars"], 0)

    def test_louis_vision_adapter_round_trip(self):
        binary = ROOT.parent / "louis-vision" / "target" / "release" / "louis-vision-bench-adapter.exe"
        if not binary.is_file():
            self.skipTest("louis-vision adapter not built")
        with LouisVisionBridge(env=deterministic_adapter_env()) as bridge:
            caps = bridge.capabilities()
            self.assertTrue(caps["ok"])
            self.assertEqual(caps["result"]["project"], "louis-vision")
            embedded = bridge.embed_text("hello benchmark", "document")
            self.assertTrue(embedded["ok"])
            self.assertEqual(embedded["result"]["dim"], 768)
            self.assertEqual(embedded["result"]["backend"], "deterministic_768")
            self.assertEqual(embedded["result"]["embed_space_tag"], "deterministic_768")
            self.assertTrue(embedded["result"]["embed_mode"])
            self.assertAlmostEqual(embedded["result"]["l2_norm"], 1.0, places=4)
            score = bridge.embed_score({"text": "same"}, "same")
            self.assertTrue(score["ok"])
            self.assertGreater(score["result"]["score"], 0.99)
            self.assertEqual(score["result"]["backend"], "deterministic_768")
            perf = bridge.perforate_text("short text", 0.65)
            self.assertTrue(perf["ok"])
            self.assertEqual(perf["result"]["text"], "short text")
            sandbox = bridge.sandbox_step(seed=20261222, size=64, ticks=1)
            self.assertTrue(sandbox["ok"])
            result = sandbox["result"]
            self.assertEqual(result["profile"], "minecraft_like")
            self.assertEqual(result["snapshot"]["profile"], "minecraft_like")
            self.assertTrue(result["success"])
            self.assertTrue(result["deterministic_success"])
            self.assertIsInstance(result["observation"], dict)
            self.assertIsInstance(result["oracle"], dict)
            self.assertIsInstance(result["action_sequence"], list)
            self.assertEqual(len(result["state_hash"]), 64)
            self.assertTrue(all(ch in "0123456789abcdef" for ch in result["state_hash"]))
            self.assertIsInstance(result["reached_count"], int)
            self.assertIsInstance(result["score_pct"], (int, float))

    def test_adapter_cmd_shutdown_round_trip(self):
        cases = [
            (
                LogisCenterBridge,
                ROOT.parent / "logis-center" / "target" / "release" / "logis-center-bench-adapter.exe",
            ),
            (
                LouisVisionBridge,
                ROOT.parent / "louis-vision" / "target" / "release" / "louis-vision-bench-adapter.exe",
            ),
        ]
        for bridge_cls, binary in cases:
            if not binary.is_file():
                continue
            for method_name in ("shutdown", "bench_shutdown"):
                with bridge_cls(env=deterministic_adapter_env()) as bridge:
                    caps = bridge.capabilities()
                    commands = [cmd["cmd"] for cmd in caps["result"]["commands"]]
                    self.assertIn("cmd_shutdown", commands)
                    self.assertIn("bench_shutdown", commands)
                    response = getattr(bridge, method_name)()
                    self.assertTrue(response["ok"], (bridge_cls.__name__, method_name))
                    self.assertEqual(response["result"]["status"], "shutdown")


if __name__ == "__main__":
    unittest.main()
