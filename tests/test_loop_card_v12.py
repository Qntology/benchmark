"""Loop card v1.2 optional statistical/reproducibility fields."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.loop_record import build_loop_card  # noqa: E402
from benchloop.loopcard import validate_loop_card  # noqa: E402


class LoopCardV12(unittest.TestCase):
    def test_schema_file_is_v12(self):
        schema = json.loads(
            (ROOT / "contracts" / "loop_card.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema["title"], "benchmark_loop_card_v1.2")
        self.assertIn("scoring_tier", schema["properties"])
        self.assertIn("judge_calibration", schema["properties"])
        self.assertIn("statistical_gate", schema["properties"])

    def test_optional_fields_validate(self):
        result = {
            "suite": "mind2web2",
            "task_id": "ad_patent",
            "run_id": "r1",
            "lever_ids": ["LE-09"],
            "owner_layer": "SCORE",
            "metric": "official_final_score",
            "scoring_mode": "native_official",
            "score": 1.0,
        }
        card = build_loop_card(
            result,
            loop_id="L12-01",
            hypothesis="h",
            changed_component="c",
            situation_topology="t",
            scoring_tier="L5_CALIBRATED_JUDGE",
            eval_reference_date="2026-12-21",
            judge_calibration={"tpr": 0.9, "tnr": 0.8},
            statistical_gate={"promoted": True},
            rust_pin_manifest="contracts/rust_pin_manifest_v1.json",
            reproducibility_locks={"dataset_commit": "abc"},
            debt_ids=["D1", "D2"],
            upstream_patches=["BI-2026-021"],
        )
        self.assertEqual(validate_loop_card(card), [])
        self.assertEqual(card["scoring_tier"], "L5_CALIBRATED_JUDGE")

    def test_invalid_tier_and_debt_cap(self):
        result = {
            "suite": "mind2web2",
            "task_id": "ad_patent",
            "run_id": "r1",
            "lever_ids": ["LE-09"],
            "owner_layer": "SCORE",
            "metric": "official_final_score",
            "scoring_mode": "native_official",
        }
        with self.assertRaises(ValueError):
            build_loop_card(
                result,
                loop_id="L12-02",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                scoring_tier="L9_UNKNOWN",
            )
        with self.assertRaises(ValueError):
            build_loop_card(
                result,
                loop_id="L12-03",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                debt_ids=["1", "2", "3", "4", "5", "6"],
            )


if __name__ == "__main__":
    unittest.main()