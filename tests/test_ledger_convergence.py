"""Ledger convergence and loop-card v1.2 hash-chain tests (temp paths only)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.ledger import read_cards, verify_chain  # noqa: E402
from benchloop.local_judge import (  # noqa: E402
    read_local_judgments,
    record_local_judgment,
)
from benchloop.local_scoring import run_all_qualifications  # noqa: E402
from benchloop.loop_record import (  # noqa: E402
    RUN_EVENTS_PATH,
    loop_cards_path_for,
    read_run_events,
    record_execution,
    record_loop_execution,
    run_events_path_for,
)
from benchloop.loopcard import validate_loop_card  # noqa: E402
from benchloop.results import append_result, read_results  # noqa: E402


class LedgerConvergence(unittest.TestCase):
    def test_blocked_and_env_error_are_never_zero_scored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run_events.jsonl"
            env_error = record_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "ad_patent",
                    "run_id": "r-env",
                    "status": "unscored_env_error",
                    "scoring_tier": "L5_CALIBRATED_JUDGE",
                    "score": 0.0,
                    "official": True,
                    "official_score": 0.0,
                },
                path=path,
            )
            self.assertIsNone(env_error["score"])
            self.assertFalse(env_error["official"])
            self.assertIsNone(env_error["official_score"])

            blocked = record_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "ad_patent",
                    "run_id": "r-blocked",
                    "status": "blocked",
                    "scoring_tier": "L1_SCHEMA_DET",
                },
                path=path,
            )
            self.assertIsNone(blocked.get("score"))
            self.assertFalse(blocked["official"])
            self.assertIsNone(blocked["official_score"])
            self.assertEqual(len(read_run_events(path)), 2)

    def test_temp_legacy_paths_are_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = root / "task_results.jsonl"
            self.assertEqual(
                run_events_path_for(legacy).resolve(),
                (root / "run_events.jsonl").resolve(),
            )
            self.assertEqual(
                loop_cards_path_for(legacy).resolve(),
                (root / "loop_cards.jsonl").resolve(),
            )
            custom = root / "custom_events.jsonl"
            self.assertEqual(
                run_events_path_for(legacy, run_events_path=custom).resolve(),
                custom.resolve(),
            )
            self.assertEqual(
                run_events_path_for(None).resolve(), RUN_EVENTS_PATH.resolve()
            )

    def test_local_judge_record_converges_to_run_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "local_judge.jsonl"
            record = record_local_judgment(
                suite="mind2web2",
                task_id="ad_patent",
                answer_text="answer",
                judge_backend="conversation",
                verdict="pass",
                evidence="ok",
                extra={"official": True, "official_score": 1.0},
                path=ledger,
            )
            self.assertFalse(record["official"])
            self.assertIsNone(record["official_score"])
            legacy = read_local_judgments(ledger)
            self.assertEqual(len(legacy), 1)
            self.assertEqual(legacy[0]["task_id"], "ad_patent")

            events = read_run_events(root / "run_events.jsonl")
            self.assertEqual(len(events), 1)
            event = events[0]
            self.assertEqual(event["scoring_tier"], "L5_CALIBRATED_JUDGE")
            self.assertEqual(event["status"], "passed")
            self.assertEqual(event["record_kind"], "local_judge")
            self.assertFalse(event["official"])
            self.assertIsNone(event["official_score"])

    def test_loop_execution_tier_gating_and_v12_hash_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events_path = root / "run_events.jsonl"
            cards_path = root / "loop_cards.jsonl"
            first = record_loop_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "ad_patent",
                    "run_id": "r-high-1",
                    "status": "passed",
                    "scoring_tier": "L5_CALIBRATED_JUDGE",
                    "lever_ids": ["LE-09"],
                    "owner_layer": "SCORE",
                    "metric": "official_final_score",
                    "scoring_mode": "native_official",
                    "score": 1.0,
                    "official": False,
                    "official_score": None,
                },
                loop_id="SA06-L01",
                hypothesis="h1",
                changed_component="c1",
                situation_topology="t1",
                run_events_path=events_path,
                ledger_path=cards_path,
                judge_calibration={"tpr": 0.9, "tnr": 0.8},
                statistical_gate={"promoted": False},
            )
            card = first["loop_card"]
            self.assertIsNotNone(card)
            self.assertEqual(validate_loop_card(card), [])
            self.assertEqual(card["schema_version"], "1.2")
            self.assertEqual(card["generation"], 0)
            self.assertEqual(card["ledger_prev"], "GENESIS")
            self.assertEqual(len(card["ledger_hash"]), 64)

            second = record_loop_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "ad_patent",
                    "run_id": "r-high-2",
                    "status": "passed",
                    "scoring_tier": "L4_CALIBRATED_SIM",
                    "lever_ids": ["LE-04"],
                    "owner_layer": "OBS",
                    "metric": "official_final_score",
                    "scoring_mode": "native_official",
                    "score": 0.5,
                    "official": False,
                    "official_score": None,
                },
                loop_id="SA06-L02",
                hypothesis="h2",
                changed_component="c2",
                situation_topology="t2",
                run_events_path=events_path,
                ledger_path=cards_path,
                eval_hygiene={"reference_reads_count": 0},
            )
            self.assertIsNotNone(second["loop_card"])
            self.assertEqual(second["loop_card"]["ledger_prev"], card["ledger_hash"])
            cards = read_cards(cards_path)
            self.assertEqual(len(cards), 2)
            self.assertEqual(verify_chain(cards), [])

            low = record_loop_execution(
                {
                    "suite": "mind2web2",
                    "task_id": "ad_patent",
                    "run_id": "r-low",
                    "status": "passed",
                    "scoring_tier": "L2_REPLAY_FUNC",
                    "lever_ids": ["LE-03"],
                    "owner_layer": "OBS",
                    "metric": "official_final_score",
                    "scoring_mode": "native_official",
                    "score": 0.2,
                    "official": False,
                    "official_score": None,
                },
                loop_id="SA06-L03",
                hypothesis="h3",
                changed_component="c3",
                situation_topology="t3",
                run_events_path=events_path,
                ledger_path=cards_path,
            )
            self.assertIsNone(low["loop_card"])
            self.assertEqual(len(read_cards(cards_path)), 2)
            self.assertEqual(len(read_run_events(events_path)), 3)

    def test_append_result_high_tier_levered_row_creates_loop_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results_path = root / "task_results.jsonl"
            row = {
                "suite": "mind2web2",
                "task_id": "ad_patent",
                "run_id": "r-result-high",
                "lever_ids": ["LE-09"],
                "owner_layer": "SCORE",
                "metric": "official_final_score",
                "scoring_mode": "native_official",
                "scoring_tier": "L5_CALIBRATED_JUDGE",
                "status": "passed",
                "score": 1.0,
                "official": False,
                "official_score": None,
                "loop_id": "SA06-R01",
                "hypothesis": "result hypothesis",
                "changed_component": "result component",
                "situation_topology": "result topology",
                "gate": {"result": "promoted"},
                "statistical_gate": {"promoted": True},
                "judge_calibration": {"tpr": 0.9, "tnr": 0.8},
            }
            returned = append_result(row, results_path)
            self.assertEqual(returned, row)
            self.assertEqual(len(read_results(results_path)), 1)
            events = read_run_events(root / "run_events.jsonl")
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["status"], "passed")
            cards = read_cards(root / "loop_cards.jsonl")
            self.assertEqual(len(cards), 1)
            self.assertEqual(validate_loop_card(cards[0]), [])
            self.assertEqual(verify_chain(cards), [])
            self.assertEqual(cards[0]["loop_id"], "SA06-R01")
            self.assertEqual(cards[0]["scoring_tier"], "L5_CALIBRATED_JUDGE")
            self.assertEqual(cards[0]["gate"]["result"], "promoted")

    def test_local_scoring_temp_run_converges_to_run_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "local_qualifications.jsonl"
            run = run_all_qualifications(path=ledger)
            self.assertFalse(run["official_leaderboard"])
            rows = [
                json.loads(line)
                for line in ledger.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(row["official_leaderboard"] is False for row in rows))
            self.assertTrue(all(row["official_score"] is None for row in rows))
            events = read_run_events(root / "run_events.jsonl")
            self.assertEqual(len(events), 4)
            self.assertTrue(all(event["scoring_tier"] == "L0_PRECOND" for event in events))
            self.assertTrue(all(event["run_id"] == run["run_id"] for event in events))
            self.assertTrue(all(event["official"] is False for event in events))
            self.assertTrue(all(event["official_score"] is None for event in events))


if __name__ == "__main__":
    unittest.main()
