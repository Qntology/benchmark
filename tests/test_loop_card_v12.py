"""Loop card v1.2 optional statistical/reproducibility fields."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.loop_record import build_loop_card  # noqa: E402
from benchloop.loopcard import (  # noqa: E402
    CANONICAL_SCORING_TIERS,
    normalize_scoring_tier,
    validate_loop_card,
)


def base_result():
    return {
        "suite": "mind2web2",
        "task_id": "ad_patent",
        "run_id": "r1",
        "lever_ids": ["LE-09"],
        "owner_layer": "SCORE",
        "metric": "official_final_score",
        "scoring_mode": "native_official",
        "score": 1.0,
    }


def base_card(**overrides):
    card = {
        "loop_id": "L12-01",
        "suite": "mind2web2",
        "validation_track": "D",
        "owner_layer": "SCORE",
        "situation_topology": "t",
        "hypothesis": "h",
        "lever_ids": ["LE-09"],
        "changed_component": "c",
        "eval_slice": {"task_id": "ad_patent", "run_id": "r1"},
        "primary_metric": "official_final_score",
        "scoring_mode": "native_official",
        "gate": {"result": "pending"},
        "ledger_prev": "GENESIS",
        "ledger_hash": "",
    }
    card.update(overrides)
    return card


class LoopCardV12(unittest.TestCase):
    def test_schema_file_is_v12(self):
        schema = json.loads(
            (ROOT / "contracts" / "loop_card.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema["title"], "benchmark_loop_card_v1.2")
        self.assertIn("scoring_tier", schema["properties"])
        self.assertIn("judge_calibration", schema["properties"])
        self.assertIn("statistical_gate", schema["properties"])
        self.assertEqual(
            schema["properties"]["scoring_tier"]["enum"][: len(CANONICAL_SCORING_TIERS)],
            list(CANONICAL_SCORING_TIERS),
        )
        for legacy in ("L1_SPEC_AUDIT", "L2_CATALOG_COVERAGE", "L3_REPLAY", "L4_INTERNAL_SCENARIO"):
            self.assertIn(legacy, schema["properties"]["scoring_tier"]["enum"])
        for field in (
            "schema_version",
            "generation",
            "runtime_profile",
            "effective_crate_pins",
            "freeze_id",
            "eval_hygiene",
            "metrics",
            "distill_isolation",
            "artifact_bundle_sha256",
            "prev_card_sha256",
            "card_sha256",
            "first_blocking_critical_node",
        ):
            self.assertIn(field, schema["properties"], field)

    def test_optional_fields_validate(self):
        card = build_loop_card(
            base_result(),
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
        self.assertEqual(card["schema_version"], "1.2")
        self.assertEqual(card["generation"], 0)

    def test_v12_field_groups_accepted(self):
        card = build_loop_card(
            base_result(),
            loop_id="L12-10",
            hypothesis="h",
            changed_component="c",
            situation_topology="t",
            scoring_tier="L4_CALIBRATED_SIM",
            generation=2,
            runtime_profile={
                "os": "Windows 11",
                "gpu_name": "RTX 4090",
                "compute_cap": "8.9",
                "vram_mib": 24564,
                "storage_mount_mode": "local_nvme_staged",
                "phase_shutdown_verified": True,
            },
            effective_crate_pins={
                "premium_discount_rev": "abc123",
                "louis_vision_rev": "def456",
                "logis_center_rev": "789abc",
                "cargo_patch_overlay_active": False,
            },
            freeze_id="freeze-2026-12-22",
            eval_hygiene={
                "eval_reference_date": "2026-12-22",
                "logis_eval_now_ms": 1790000000000,
                "task_revision_hash": "deadbeef",
                "applied_harness_patches": ["BI-2026-021"],
                "reference_reads_count": 0,
            },
            metrics={
                "raw_score": 0.4,
                "post_stratified_score": 0.45,
                "kish_ess": 12.5,
                "rogan_gladen_p_hat": 0.5,
                "youden_j": 0.4,
                "delta_j_ci95": [0.1, 0.3],
                "paired_bootstrap_ci95_delta": [0.05, 0.25],
            },
            distill_isolation={
                "total_eligible_ess": 100.0,
                "knots_ties_cka_gain": 0.02,
                "olora_orthogonality_max_cos": 0.1,
                "wire_sizes_verified": True,
            },
            artifact_bundle_sha256="a" * 64,
            prev_card_sha256="b" * 64,
            card_sha256="c" * 64,
            first_blocking_critical_node="critical.node.1",
        )
        self.assertEqual(validate_loop_card(card), [])
        self.assertEqual(card["generation"], 2)
        self.assertEqual(card["runtime_profile"]["storage_mount_mode"], "local_nvme_staged")
        self.assertEqual(card["first_blocking_critical_node"], "critical.node.1")

    def test_legacy_tier_alias_accepted_and_normalized(self):
        self.assertEqual(normalize_scoring_tier("L3_REPLAY"), "L2_REPLAY_FUNC")
        self.assertEqual(normalize_scoring_tier("L2_CATALOG_COVERAGE"), "L1_SCHEMA_DET")
        self.assertEqual(normalize_scoring_tier("L4_CALIBRATED_SIM"), "L4_CALIBRATED_SIM")
        self.assertIsNone(normalize_scoring_tier("L9_UNKNOWN"))
        card = base_card(scoring_tier="L3_REPLAY")
        self.assertEqual(validate_loop_card(card), [])
        card = base_card(scoring_tier="L4_INTERNAL_SCENARIO")
        self.assertEqual(validate_loop_card(card), [])

    def test_loop_d_official_tier_rejected(self):
        for track in ("Loop_D", "D"):
            card = base_card(
                validation_track=track,
                scoring_tier="OFFICIAL_LOOP_R",
                statistical_gate={"promoted": True},
            )
            errors = validate_loop_card(card)
            self.assertTrue(any("OFFICIAL_LOOP_R" in e for e in errors), errors)

    def test_promoted_l5_requires_statistical_gate(self):
        card = base_card(
            scoring_tier="L5_CALIBRATED_JUDGE",
            gate={"result": "promoted"},
        )
        errors = validate_loop_card(card)
        self.assertTrue(any("statistical_gate" in e for e in errors), errors)
        card["statistical_gate"] = {"promoted": False}
        errors = validate_loop_card(card)
        self.assertTrue(any("statistical_gate" in e for e in errors), errors)
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-11",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                gate_result="promoted",
                scoring_tier="L5_CALIBRATED_JUDGE",
            )
        card["statistical_gate"] = {"promoted": True}
        self.assertEqual(validate_loop_card(card), [])

    def test_fuse_direct_rejected(self):
        card = base_card(runtime_profile={"storage_mount_mode": "fuse_direct"})
        errors = validate_loop_card(card)
        self.assertTrue(any("fuse_direct" in e for e in errors), errors)
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-12",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                runtime_profile={"storage_mount_mode": "fuse_direct"},
            )

    def test_l4_reference_reads_rejected(self):
        card = base_card(
            scoring_tier="L4_CALIBRATED_SIM",
            eval_hygiene={"reference_reads_count": 1},
        )
        errors = validate_loop_card(card)
        self.assertTrue(any("reference_reads_count" in e for e in errors), errors)
        card["eval_hygiene"] = {"reference_reads_count": 0}
        self.assertEqual(validate_loop_card(card), [])

    def test_wire_sizes_verified_false_rejected(self):
        card = base_card(distill_isolation={"wire_sizes_verified": False})
        errors = validate_loop_card(card)
        self.assertTrue(any("wire_sizes_verified" in e for e in errors), errors)

    def test_generation_negative_rejected(self):
        card = base_card(generation=-1)
        errors = validate_loop_card(card)
        self.assertTrue(any("generation" in e for e in errors), errors)
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-13",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                generation=-1,
            )

    def test_schema_version_mismatch_rejected(self):
        card = base_card(schema_version="1.1")
        errors = validate_loop_card(card)
        self.assertTrue(any("schema_version" in e for e in errors), errors)
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-14",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                schema_version="1.1",
            )

    def test_invalid_lever_id_rejected(self):
        card = base_card(lever_ids=["LE-14"])
        errors = validate_loop_card(card)
        self.assertTrue(any("LE-01" in e for e in errors), errors)

    def test_invalid_tier_and_debt_cap(self):
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-02",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                scoring_tier="L9_UNKNOWN",
            )
        with self.assertRaises(ValueError):
            build_loop_card(
                base_result(),
                loop_id="L12-03",
                hypothesis="h",
                changed_component="c",
                situation_topology="t",
                debt_ids=["1", "2", "3", "4", "5", "6"],
            )


if __name__ == "__main__":
    unittest.main()
