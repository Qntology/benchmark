import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import judge  # noqa: E402
from benchloop.improvement_loop import HoldoutReused, agree, decide, needs_groups, read_loops, record_loop  # noqa: E402


def scores(values, prefix="h"):
    return {f"{prefix}{i}": v for i, v in enumerate(values)}


LOW = scores([0.5, 0.6] * 10)
HIGH = scores([0.8, 0.9] * 10)


def run(baseline=LOW, candidate=HIGH, **kw):
    return decide(probe="p", project="louis-vision", baseline=baseline, candidate=candidate, **kw)


class ImprovementLoop(unittest.TestCase):
    def test_reliable_gain_is_adopted_and_never_official(self):
        record = run()
        self.assertEqual(record["decision"], "adopt")
        self.assertFalse(record["official"])
        self.assertIsNone(record["official_score"])

    def test_noise_is_rejected(self):
        noisy = scores([0.6, 0.5] * 10)
        self.assertEqual(run(candidate=noisy)["decision"], "reject")

    def test_worse_is_rejected(self):
        self.assertEqual(run(baseline=HIGH, candidate=LOW)["decision"], "reject")

    def test_solved_probe_asks_for_a_harder_scenario(self):
        full = scores([1.0] * 20)
        self.assertEqual(run(baseline=full, candidate=full)["decision"], "saturated")

    def test_breaking_a_solved_probe_is_a_rejection_not_saturation(self):
        self.assertEqual(run(baseline=scores([1.0] * 20), candidate=LOW)["decision"], "reject")

    def test_guard_regression_vetoes_a_gain(self):
        record = run(guards={"g": (scores([1.0, 1.0]), scores([1.0, 0.9]))})
        self.assertEqual((record["decision"], record["guards"]["broken"]), ("reject", ["g"]))

    def test_average_guard_forgives_chance_but_not_a_drop(self):
        # A game on random maps: single maps go up and down, the average stays.
        before = scores([1.0, 0.9, 0.8, 1.0] * 50)
        shuffled = scores([0.9, 1.0, 1.0, 0.8] * 50)
        record = run(average_guards={"flat": (before, shuffled)})
        self.assertEqual(record["decision"], "adopt")
        self.assertEqual(record["guards"]["checked"], ["flat"])
        self.assertEqual(run(guards={"flat": (before, shuffled)})["decision"], "reject")
        worse = scores([v - 0.05 for v in before.values()])
        record = run(average_guards={"flat": (before, worse)})
        self.assertEqual((record["decision"], record["guards"]["broken"]), ("reject", ["flat"]))

    def test_average_guard_with_too_few_cases_counts_against_the_candidate(self):
        before, after = scores([1.0, 0.0] * 3), scores([0.0, 1.0] * 3)
        self.assertEqual(run(average_guards={"flat": (before, after)})["decision"], "reject")

    def test_few_cases_are_inconclusive(self):
        self.assertEqual(run(baseline=scores([0.1] * 5), candidate=scores([0.9] * 5))["decision"], "inconclusive")

    def test_development_cases_cannot_decide(self):
        with self.assertRaises(ValueError):
            run(dev_cases=["h3"])

    def test_different_cases_cannot_be_compared(self):
        with self.assertRaises(ValueError):
            run(candidate=scores([0.9] * 20, "x"))

    def test_holdout_decides_once_per_probe(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = Path(folder) / "loops.jsonl"
            row = record_loop(run(), change="c", ledger=ledger)
            self.assertEqual(row["loop_id"], "IL-001")
            with self.assertRaises(HoldoutReused):
                run(history=read_loops(ledger))
            fresh = run(baseline=scores([0.5] * 20, "n"), candidate=scores([0.9] * 20, "n"), history=read_loops(ledger))
            self.assertEqual(fresh["decision"], "adopt")

    def test_nothing_is_adopted_unless_both_calculations_agree(self):
        self.assertEqual(agree(run(), {"verdict": "gain"}, "sha")["decision"], "adopt")
        self.assertEqual(agree(run(), {"verdict": "no_gain"}, "sha")["decision"], "inconclusive")
        worse = agree(run(), {"verdict": "slice_worse", "worse_slices": [{"slice": "ar"}]}, "sha")
        self.assertEqual((worse["decision"], worse["judge"]["program_sha256"]), ("reject", "sha"))
        self.assertIn("ar", worse["next"])
        # The judge never turns a rejection into an adoption.
        self.assertEqual(agree(run(candidate=LOW), {"verdict": "gain"}, "sha")["decision"], "reject")

    def test_without_the_judge_there_is_no_decision(self):
        with unittest.mock.patch.dict("os.environ", {"PD_JUDGE": "gone.exe"}), self.assertRaises(judge.JudgeMissing):
            judge.program()

    def test_cases_that_move_together_are_not_counted_one_by_one(self):
        benchmarks = {"pages": {"probe": "p", "moves_together": "site"}, "texts": {"probe": "q"}}
        self.assertIn("site", needs_groups("p", False, benchmarks)[0])
        self.assertEqual([needs_groups("p", True, benchmarks), needs_groups("q", False, benchmarks)], [[], []])

    def test_the_real_judge_gives_the_same_answer(self):
        try:
            judge.program()
        except judge.JudgeMissing as error:
            self.skipTest(str(error))
        questions = [{"ask": "gain", "before": LOW, "after": after} for after in (HIGH, LOW, scores([0.6, 0.5] * 10))]
        verdicts = [answer["verdict"] for answer in judge.ask(questions)]
        self.assertEqual(verdicts, ["gain", "no_gain", "no_gain"])
        with self.assertRaises(judge.JudgeMissing):
            judge.ask([{"ask": "gain", "before": LOW, "after": {}}])


if __name__ == "__main__":
    unittest.main()
