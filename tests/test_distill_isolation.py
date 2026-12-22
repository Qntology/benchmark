"""BM-SD / CL-OVF contract scaffolding checks."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.distill_isolation import (  # noqa: E402
    cl_ovf_stage_ids,
    load_contract,
    validate_cl_ovf_evidence,
    validate_distill_isolation,
    validate_student_head,
    wire_sizes_ok,
)


class DistillIsolationContract(unittest.TestCase):
    def test_contract_constants(self):
        contract = load_contract()
        self.assertEqual(contract["wire_sizes_bytes"], [36, 124, 944, 2368, 34816])
        self.assertEqual(contract["student_heads"]["MCDH"]["params"], 5916672)
        self.assertEqual(contract["student_heads"]["MCTH-X"]["params"], 2777088)
        stages = {stage["id"]: stage for stage in contract["cl_ovf_stages"]}
        self.assertEqual(len(stages), 6)
        self.assertEqual(stages["consensus_lock"]["constants"]["CONSENSUS_MATCH_COS"], 0.88)
        self.assertEqual(stages["consensus_lock"]["constants"]["CONSENSUS_LOCK_CONFIRMATIONS"], 3)
        self.assertEqual(contract["overfit_thresholds"]["norm_ratio_max"], 0.15)
        self.assertEqual(contract["overfit_thresholds"]["protected_accessible_traits_hex"], "0x0003")

    def test_wire_sizes_and_student_heads(self):
        self.assertTrue(wire_sizes_ok(True))
        self.assertTrue(wire_sizes_ok([34816, 36, 2368, 124, 944]))
        self.assertFalse(wire_sizes_ok([36, 124, 944, 2368]))
        self.assertFalse(wire_sizes_ok(False))
        self.assertTrue(validate_student_head("MCDH", 5916672))
        self.assertFalse(validate_student_head("MCDH", 1))
        self.assertFalse(validate_student_head("unknown", 5916672))

    def test_validate_distill_isolation_record(self):
        record = {
            "total_eligible_ess": 100.0,
            "knots_ties_cka_gain": 0.02,
            "olora_orthogonality_max_cos": 0.01,
            "wire_sizes_verified": True,
        }
        self.assertEqual(validate_distill_isolation(record), [])
        broken = dict(record, wire_sizes_verified=False)
        self.assertTrue(validate_distill_isolation(broken))
        missing = {"knots_ties_cka_gain": 0.1}
        self.assertTrue(validate_distill_isolation(missing))

    def test_all_six_cl_ovf_stages_required(self):
        ids = cl_ovf_stage_ids()
        self.assertEqual(len(ids), 6)
        good = {"cl_ovf_stages": {stage: {"passed": True} for stage in ids}}
        self.assertEqual(validate_cl_ovf_evidence(good), [])
        bad = {"cl_ovf_stages": {ids[0]: {"passed": True}}}
        errors = validate_cl_ovf_evidence(bad)
        self.assertEqual(len(errors), 5)


if __name__ == "__main__":
    unittest.main()
