"""Statistical gates for calibrated judge and loop promotion."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.stats_gate import (  # noqa: E402
    calibration_weights,
    delta_youden_bootstrap,
    evaluate_statistical_gate,
    holm_bonferroni,
    judge_calibration,
    judge_stability_ok,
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

    def test_negative_ci_does_not_promote(self):
        gate = statistical_gate(
            paired_ci={"ci_low": -0.5, "ci_high": -0.1},
            holm=[{"reject": True}],
            pass_k=0.8,
            min_pass_k=0.5,
            calibration={"passes_youden_gate": True},
        )
        self.assertFalse(gate["checks"]["paired_ci_excludes_zero"])
        self.assertFalse(gate["promoted"])
        # Only a strictly positive lower bound can promote.
        boundary = statistical_gate(
            paired_ci={"ci_low": 0.0, "ci_high": 0.2},
            holm=[{"reject": True}],
            pass_k=0.8,
            min_pass_k=0.5,
            calibration={"passes_youden_gate": True},
        )
        self.assertFalse(boundary["checks"]["paired_ci_excludes_zero"])
        self.assertFalse(boundary["promoted"])

    def test_youden_gate_requires_050(self):
        # J = 0.8 + 0.6 - 1 = 0.4 fails the 0.50 threshold.
        result = judge_calibration(0.5, 0.8, 0.6)
        self.assertAlmostEqual(result["youden_j"], 0.4)
        self.assertFalse(result["passes_youden_gate"])
        # J = 0.5 exactly passes.
        boundary = judge_calibration(0.5, 0.75, 0.75)
        self.assertAlmostEqual(boundary["youden_j"], 0.5)
        self.assertTrue(boundary["passes_youden_gate"])

    def test_paired_bootstrap_default_n_boot(self):
        result = paired_bootstrap_ci([0.0, 0.0], [1.0, 1.0])
        self.assertEqual(result["n_boot"], 5000)

    def test_rogan_gladen_full_variance_and_clipped(self):
        q, tpr, tnr, n, m_pos, m_neg = 0.6, 0.9, 0.8, 100, 50, 40
        pi = (q + tnr - 1.0) / (tpr + tnr - 1.0)
        youden = tpr + tnr - 1.0
        expected_var = (
            q * (1.0 - q) / n
            + pi * pi * tpr * (1.0 - tpr) / m_pos
            + (1.0 - pi) * (1.0 - pi) * tnr * (1.0 - tnr) / m_neg
        ) / (youden * youden)
        eval_only = rogan_gladen_pi_hat(q, tpr, tnr, n=n)
        full = rogan_gladen_pi_hat(
            q, tpr, tnr, n=n, m_positive=m_pos, m_negative=m_neg
        )
        self.assertAlmostEqual(full["se"], expected_var**0.5)
        self.assertGreater(full["se"], eval_only["se"])
        self.assertFalse(full["clipped"])
        # observed_rate=0.05 with sp=0.8 implies a negative raw prevalence.
        low = rogan_gladen_pi_hat(0.05, 0.9, 0.8)
        self.assertTrue(low["clipped"])
        self.assertEqual(low["rogan_gladen_pi_hat"], 0.0)

    def test_delta_youden_bootstrap(self):
        positives = [True] * 8 + [False] * 2
        negatives = [False] * 8 + [True] * 2
        same = delta_youden_bootstrap(
            positives, negatives, positives, negatives, n_boot=500, seed=11
        )
        self.assertAlmostEqual(same["delta"], 0.0)
        self.assertEqual(same["n_boot"], 500)
        self.assertLessEqual(same["ci_low"], 0.0)
        self.assertGreaterEqual(same["ci_high"], 0.0)
        self.assertFalse(same["significant"])
        self.assertAlmostEqual(same["j_a"], 0.6)
        self.assertAlmostEqual(same["j_b"], 0.6)

        stronger_pos = [True] * 10
        stronger_neg = [False] * 10
        weaker_pos = [True] * 5 + [False] * 5
        weaker_neg = [False] * 5 + [True] * 5
        diff = delta_youden_bootstrap(
            stronger_pos,
            stronger_neg,
            weaker_pos,
            weaker_neg,
            n_boot=500,
            seed=11,
        )
        self.assertAlmostEqual(diff["delta"], 1.0)
        self.assertGreater(diff["ci_low"], 0.0)
        self.assertTrue(diff["significant"])

    def test_judge_stability_ok(self):
        self.assertTrue(judge_stability_ok(0.6, (-0.05, 0.10)))
        self.assertFalse(judge_stability_ok(0.4, (-0.05, 0.10)))
        self.assertFalse(judge_stability_ok(0.6, (0.01, 0.20)))
        self.assertFalse(judge_stability_ok(0.6, (-0.20, -0.01)))
        self.assertTrue(
            judge_stability_ok(0.6, {"ci_low": -0.05, "ci_high": 0.10})
        )
        self.assertFalse(
            judge_stability_ok(0.6, {"ci_low": 0.01, "ci_high": 0.10})
        )
        self.assertTrue(judge_stability_ok(0.6, None))
        self.assertTrue(judge_stability_ok(0.45, (-0.05, 0.10), min_j=0.40))

    def test_statistical_gate_judge_stability(self):
        base = {
            "paired_ci": {"ci_low": 0.1, "ci_high": 0.2},
            "holm": [{"reject": True}],
            "pass_k": 0.8,
            "min_pass_k": 0.5,
            "calibration": {"passes_youden_gate": True},
        }
        stable = statistical_gate(
            **base,
            judge_stability={"youden_j": 0.6, "delta_j_ci95": (-0.05, 0.10)},
        )
        self.assertTrue(stable["checks"]["judge_stability"])
        self.assertTrue(stable["promoted"])
        drifted = statistical_gate(
            **base,
            judge_stability={"youden_j": 0.6, "delta_j_ci95": (0.05, 0.20)},
        )
        self.assertFalse(drifted["checks"]["judge_stability"])
        self.assertFalse(drifted["promoted"])
        weak = statistical_gate(
            **base,
            judge_stability={"youden_j": 0.4, "delta_j_ci95": (-0.05, 0.10)},
        )
        self.assertFalse(weak["checks"]["judge_stability"])
        self.assertFalse(weak["promoted"])


class StatisticalGatePipeline(unittest.TestCase):
    def test_evaluate_statistical_gate_promotes_real_improvement(self):
        evidence = {
            "baseline": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "candidate": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            "p_values": [0.001, 0.01],
            "pass_k": 1.0,
            "min_pass_k": 0.5,
            "calibration": {
                "observed_rate": 0.6,
                "tpr": 0.9,
                "tnr": 0.8,
                "n": 100,
                "m_positive": 50,
                "m_negative": 40,
            },
            "judge_stability": {"youden_j": 0.7, "delta_j_ci95": (-0.05, 0.10)},
            "n_boot": 200,
        }
        result = evaluate_statistical_gate(evidence)
        self.assertIsNotNone(result["paired_bootstrap_ci"])
        self.assertIsNotNone(result["holm_bonferroni"])
        self.assertIn("clipped", result["calibration"])
        self.assertTrue(result["statistical_gate"]["promoted"])

    def test_evaluate_statistical_gate_rejects_negative_ci(self):
        evidence = {
            "baseline": [1.0, 1.0, 1.0, 1.0],
            "candidate": [0.0, 0.0, 0.0, 0.0],
            "p_values": [0.001],
            "pass_k": 1.0,
            "calibration": {"observed_rate": 0.6, "tpr": 0.9, "tnr": 0.8},
            "n_boot": 200,
        }
        result = evaluate_statistical_gate(evidence)
        self.assertFalse(result["statistical_gate"]["checks"]["paired_ci_excludes_zero"])
        self.assertFalse(result["statistical_gate"]["promoted"])


if __name__ == "__main__":
    unittest.main()
