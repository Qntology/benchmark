"""Statistical gates for calibrated judge and loop promotion."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.stats_gate import (  # noqa: E402
    calibration_weights,
    holm_bonferroni,
    judge_calibration,
    kish_ess,
    paired_bootstrap_ci,
    pass_hat_k,
    rogan_gladen_pi_hat,
    statistical_gate,
    weighted_rate,
)


class StatsGate(unittest.TestCase):
    def test_rogan_gladen_and_youden_gate(self):
        result = rogan_gladen_pi_hat(0.6, 0.9, 0.8, n=100)
        self.assertAlmostEqual(result["youden_j"], 0.7)
        self.assertAlmostEqual(result["rogan_gladen_pi_hat"], 0.4 / 0.7)
        self.assertIsNotNone(result["se"])
        self.assertTrue(judge_calibration(0.6, 0.9, 0.8)["passes_youden_gate"])
        self.assertFalse(judge_calibration(0.6, 0.6, 0.6)["passes_youden_gate"])

    def test_pass_hat_k(self):
        self.assertEqual(pass_hat_k([True, True, True], 3), 1.0)
        self.assertEqual(pass_hat_k([True, True, False], 2), 1 / 3)
        self.assertEqual(pass_hat_k([True], 2), 0.0)
        self.assertEqual(pass_hat_k([False, False], 1), 0.0)

    def test_holm_bonferroni(self):
        rows = holm_bonferroni([0.01, 0.04, 0.03], alpha=0.05)
        self.assertEqual([row["index"] for row in rows], [0, 2, 1])
        self.assertTrue(rows[0]["reject"])
        self.assertFalse(rows[-1]["reject"])

    def test_paired_bootstrap_and_ess(self):
        result = paired_bootstrap_ci(
            [0.0, 0.0, 0.0, 0.0],
            [1.0, 1.0, 1.0, 1.0],
            n_boot=200,
            seed=7,
        )
        self.assertGreater(result["ci_low"], 0.0)
        self.assertAlmostEqual(result["mean_diff"], 1.0)
        self.assertAlmostEqual(kish_ess([1, 1, 1, 1]), 4.0)
        self.assertLess(kish_ess([1, 1, 1, 10]), 4.0)

    def test_calibration_weights_and_gate(self):
        weights = calibration_weights(
            {"easy": 66, "medium": 80, "hard": 12},
            {"easy": 83, "medium": 143, "hard": 74},
        )
        self.assertAlmostEqual(weights["easy"], 0.6623, places=3)
        self.assertAlmostEqual(weights["medium"], 0.9414, places=3)
        self.assertAlmostEqual(weights["hard"], 3.2478, places=3)
        self.assertAlmostEqual(
            weighted_rate([1, 0, 1], [weights["easy"], weights["medium"], weights["hard"]]),
            (weights["easy"] + weights["hard"])
            / (weights["easy"] + weights["medium"] + weights["hard"]),
        )
        gate = statistical_gate(
            paired_ci={"ci_low": 0.1, "ci_high": 0.2},
            holm=[{"reject": True}],
            pass_k=0.8,
            min_pass_k=0.5,
            calibration={"passes_youden_gate": True},
        )
        self.assertTrue(gate["promoted"])


if __name__ == "__main__":
    unittest.main()