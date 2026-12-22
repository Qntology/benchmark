"""OSWorld-local OSWL-01..03 internal_scenario runs are recorded and local-only."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class OSworldLocalRuns(unittest.TestCase):
    def test_passed_scenarios_match_ledger_results(self):
        scenarios = json.loads((ROOT / "suites" / "osworld-local" / "scenarios.json").read_text(encoding="utf-8"))
        by_id = {s["id"]: s for s in scenarios["scenarios"]}
        rows = _jsonl(ROOT / "ledger" / "task_results.jsonl")
        for sid in ("OSWL-01", "OSWL-02", "OSWL-03", "OSWL-04", "OSWL-05", "OSWL-06", "OSWL-07"):
            scenario = by_id[sid]
            self.assertEqual(scenario["status"], "passed", sid)
            self.assertEqual(scenario["score"], 1.0, sid)
            match = [r for r in rows if r["task_id"] == sid and r["run_id"] == scenario["run_id"]]
            self.assertTrue(match, f"{sid} run_id not found in task_results.jsonl")
            last = match[-1]
            self.assertEqual(last["status"], "passed")
            self.assertFalse(last["official"])
            self.assertEqual(last["scoring_mode"], "internal_scenario")
            self.assertEqual(len(last["details"]["checks"]), scenario["checks_passed"])
            self.assertTrue(all(c["ok"] for c in last["details"]["checks"]))

    def test_all_seven_scenarios_are_passed(self):
        scenarios = json.loads((ROOT / "suites" / "osworld-local" / "scenarios.json").read_text(encoding="utf-8"))
        by_id = {s["id"]: s for s in scenarios["scenarios"]}
        self.assertEqual(len(by_id), 7)
        for sid in ("OSWL-01", "OSWL-02", "OSWL-03", "OSWL-04", "OSWL-05", "OSWL-06", "OSWL-07"):
            self.assertEqual(by_id[sid]["status"], "passed", sid)
            self.assertEqual(by_id[sid]["score"], 1.0, sid)


if __name__ == "__main__":
    unittest.main()
