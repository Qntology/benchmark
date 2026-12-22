"""Cross-repo Rust adapter and pin-manifest integration."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.logis_center import LogisCenterBridge  # noqa: E402
from benchloop.bridge.louis_vision import LouisVisionBridge  # noqa: E402
from benchloop.bridge.specs import load_adapter_spec, validate_adapter_spec  # noqa: E402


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

    def test_pin_contract_schema(self):
        contract = json.loads(
            (ROOT / "contracts" / "rust_pin_manifest_v1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(contract["schema"], "benchmark_rust_pin_manifest_v1")
        self.assertEqual(contract["effective_crate_pins"]["logis-center"]["drift_commits"]["premium-discount"], 32)
        self.assertEqual(contract["effective_crate_pins"]["logis-center"]["drift_commits"]["louis-vision"], 21)
        self.assertEqual(contract["effective_crate_pins"]["louis-vision"]["drift_commits"]["premium-discount"], 6)
        self.assertEqual(contract["effective_crate_pins"]["premium-discount/apps"]["drift_commits"]["louis-vision"], 8)
        self.assertEqual(
            contract["embed_contract"]["model_id"], "google/embeddinggemma-2"
        )

    def test_logis_center_adapter_round_trip(self):
        binary = ROOT.parent / "logis-center" / "target" / "release" / "logis-center-bench-adapter.exe"
        if not binary.is_file():
            self.skipTest("logis-center adapter not built")
        with LogisCenterBridge() as bridge:
            caps = bridge.capabilities()
            self.assertTrue(caps["ok"])
            self.assertEqual(caps["result"]["project"], "logis-center")
            perf = bridge.perforate_text("short text", 0.65)
            self.assertTrue(perf["ok"])
            self.assertEqual(perf["result"]["text"], "short text")
            search = bridge.search_scope("bill of lading vessel", 3)
            self.assertTrue(search["ok"])
            self.assertTrue(search["result"]["results"])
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

    def test_louis_vision_adapter_round_trip(self):
        binary = ROOT.parent / "louis-vision" / "target" / "release" / "louis-vision-bench-adapter.exe"
        if not binary.is_file():
            self.skipTest("louis-vision adapter not built")
        with LouisVisionBridge() as bridge:
            caps = bridge.capabilities()
            self.assertTrue(caps["ok"])
            self.assertEqual(caps["result"]["project"], "louis-vision")
            embedded = bridge.embed_text("hello benchmark", "document")
            self.assertTrue(embedded["ok"])
            self.assertEqual(embedded["result"]["dim"], 768)
            self.assertEqual(embedded["result"]["backend"], "deterministic_768")
            self.assertAlmostEqual(embedded["result"]["l2_norm"], 1.0, places=4)
            score = bridge.embed_score({"text": "same"}, "same")
            self.assertTrue(score["ok"])
            self.assertGreater(score["result"]["score"], 0.99)
            perf = bridge.perforate_text("short text", 0.65)
            self.assertTrue(perf["ok"])
            self.assertEqual(perf["result"]["text"], "short text")
            sandbox = bridge.sandbox_step(seed=20261222, size=64, ticks=1)
            self.assertTrue(sandbox["ok"])
            self.assertEqual(sandbox["result"]["profile"], "minecraft_like")
            self.assertEqual(
                sandbox["result"]["snapshot"]["profile"], "minecraft_like"
            )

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
            with bridge_cls() as bridge:
                caps = bridge.capabilities()
                commands = [cmd["cmd"] for cmd in caps["result"]["commands"]]
                self.assertIn("cmd_shutdown", commands)
                response = bridge.shutdown()
                self.assertTrue(response["ok"])


if __name__ == "__main__":
    unittest.main()
