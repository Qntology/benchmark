import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import evidence  # noqa: E402
from benchloop.round_card import measure  # noqa: E402
from benchloop.scenario_run import HEADER  # noqa: E402


class EvidenceTests(unittest.TestCase):
    def test_the_words_of_the_app_and_the_counts_come_from_the_run_itself(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            run = place / "run.log"
            run.write_text(f"{HEADER} now app.exe\nLoading google/embeddinggemma-2 on Rocm\n[ROWS] 12 of them\n[ROWS] once more\nnoise\n", encoding="utf-8")
            (place / "count.py").write_text("import sys\nprint('STAGE rows: 12 of', sys.argv[1])\n", encoding="utf-8")
            (place / "broken.py").write_text("raise SystemExit('no such page')\n", encoding="utf-8")
            flow = [{"stage": "rows", "trace": ["[ROWS]"]}, {"stage": "kind", "trace": ["[KIND]"]}, {"stage": "store"}]
            (place / "cargo.log").write_text("   Compiling x\nrunning 2 tests\ntest a::rows_are_cut ... ok\ntest a::cards ... FAILED\nfailures:\ntest result: FAILED. 1 passed\n", encoding="utf-8")
            failed = evidence.gather(place / "out.log", [run], ["count.py 13", "broken.py"], evidence.traces(flow), place, [place / "cargo.log"])
            text = (place / "out.log").read_text(encoding="utf-8")
            self.assertEqual(failed, ["broken.py"])
            for line in (f"{HEADER} now app.exe", "Loading google/embeddinggemma-2 on Rocm", "[ROWS] 12 of them", "no line in run.log: [KIND]", "$ count.py 13", "STAGE rows: 12 of 13", "no such page",
                         "test a::rows_are_cut ... ok", "test a::cards ... FAILED", "test result: FAILED. 1 passed"):
                self.assertIn(line, text)
            self.assertNotIn("once more", text)
            self.assertNotIn("Compiling", text)
            run.write_text("[ROWS] 12\n", encoding="utf-8")
            self.assertIn("run.log was not started with scripts/run_offline.py", evidence.proof(run, ["[ROWS]"]))


    def test_the_counts_of_a_run_that_was_told_the_truth_are_no_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            (place / "run.log").write_text(f"{HEADER} now app.exe\n", encoding="utf-8")
            (place / "count.py").write_text("print('TOLD: a diagnosis, not a score\\nSTAGE rows: 5 of 5')\n", encoding="utf-8")
            self.assertEqual(evidence.gather(place / "out.log", [place / "run.log"], ["count.py"], [], place), ["count.py"])

    def test_how_precisely_the_models_answered_is_counted_in_every_run(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            for name, said in (("a.log", "layers 1461 MB\n" * 3), ("b.log", "layers 1461 MB\nlayers 843 MB\n"), ("c.log", "nothing\n")):
                (place / name).write_text(f"{HEADER} now app.exe\n{said}", encoding="utf-8")
            words = {"Large": {"Q8": r"layers 1\d{3} MB", "Q4": r"layers 8\d\d MB"}, "Small": {"Q8": "small"}}
            evidence.gather(place / "out.log", [place / "a.log", place / "b.log", place / "c.log"], [], [], place, precision=words)
            text = (place / "out.log").read_text(encoding="utf-8")
            self.assertEqual([line for line in text.splitlines() if line.startswith("PRECISION")], ["PRECISION Large: Q8 3, Q4 0", "PRECISION Large: Q8 1, Q4 1"])
            self.assertEqual(evidence.precise(text), [("a", {"Large": {"Q8": 3, "Q4": 0}}), ("b", {"Large": {"Q8": 1, "Q4": 1}}), ("c", {})], "run by run, not in one sum")

    def test_what_an_app_left_on_the_disk_stands_in_the_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder) / "run.log"
            run.write_text(f"{HEADER} now app.exe\nnoise\n\nLEFT 12407 MB in LOGIS_APP_DIR\n", encoding="utf-8")
            self.assertIn("LEFT 12407 MB in LOGIS_APP_DIR", evidence.proof(run, []))

    def test_the_counts_go_into_the_card_with_their_lines(self):
        flow = [{"stage": "rows"}, {"stage": "fields"}, {"stage": "store"}, {"stage": "kind"}]
        text = "STAGE rows: 12 of 13 records\n$ more\nSTAGE fields: 3 of 5 columns\nSTAGE fields: 7 of 9 values\nSTAGE other: 1 of 1\nSTAGE kind: 0 of 0 lists"
        card = {"nn": {"scenario": "lists", "stages": {"store": {"not_measured": "stops before"}, "rows": {"passed": 1, "total": 1, "quote": "old"}}}}
        self.assertEqual(evidence.enter(card, "nn", "run.log", text, flow), ["kind"])
        self.assertEqual(card["nn"]["stages"]["rows"], {"passed": 12, "total": 13, "quote": "STAGE rows: 12 of 13 records"})
        self.assertEqual(measure(card["nn"]["stages"]["fields"], text), (10, 14), "lists and pages together")
        self.assertEqual(card["nn"]["stages"]["store"], {"not_measured": "stops before"})
        self.assertEqual(evidence.enter(card, "nn_after", "after.log", "STAGE rows: 13 of 13 records", flow), ["fields", "kind"], "what was seen before has to be seen again")
        self.assertEqual((card["nn_after"]["log"], sorted(card["nn_after"]["stages"])), ("after.log", ["rows", "store"]))

    def test_what_every_world_gave_stands_right_behind_its_stage(self):
        text = "STAGE rows: 12 of 13 blocks\nEACH rows: 5/5 7/8\nSTAGE fields: 3 of 5 columns\nSTAGE rows: 2 of 2 blocks\n  open: rungs\nEACH rows: 9/9\n"
        found = evidence.results(text, [{"stage": "rows"}, {"stage": "fields"}])
        self.assertEqual([part.get("each") for part in found["rows"]["parts"]], ["5/5 7/8", None])
        self.assertNotIn("each", found["fields"])

    def test_the_failed_checks_are_known_by_name(self):
        text = "\n".join(["STAGE rows: 1 of 3 rows", evidence.fails("rows", ["list-1 A|1", "list-2\n B"]), "STAGE rows: 2 of 2 rows", evidence.fails("rows", []),
                          "STAGE fields: 7 of 8 columns", "EACH fields: 3/4 4/4", evidence.fails("fields", ["list-1 Total"]), "STAGE kind: 0 of 1 pages", "more"])
        found = evidence.results(text, [{"stage": "rows"}, {"stage": "fields"}, {"stage": "kind"}])
        self.assertEqual([part["fails"] for part in found["rows"]["parts"]], [["list-1 A/1", "list-2 B"], []])
        self.assertEqual((found["fields"]["each"], found["fields"]["fails"]), ("3/4 4/4", ["list-1 Total"]))
        self.assertNotIn("fails", found["kind"], "a counter that names nothing does not say that nothing failed")
        many = [f"page {number}" for number in range(evidence.LISTED + 1)]
        long = "\n".join([f"STAGE rows: 0 of {len(many)} rows", evidence.fails("rows", many)])
        listed = evidence.results(long, [{"stage": "rows"}])["rows"]
        self.assertEqual((listed["fails_in_log"], "fails" in listed), (len(many), False), "a card is no place for thousands of names")
        self.assertEqual(evidence.failed_checks(listed, long), many)
        self.assertEqual(measure(listed, long), (0, len(many)))
        with self.assertRaisesRegex(ValueError, "does not name"):
            measure(listed, long.replace("page 7 |", "page 7"))
        self.assertEqual([measure(found[stage], text) for stage in ("rows", "fields")], [(3, 5), (7, 8)])
        with self.assertRaisesRegex(ValueError, "name as many checks"):
            measure({**found["fields"], "fails": []}, text)

    def test_failures_of_a_stage_that_is_not_ones_own_are_named(self):
        text = "STAGE rows: 3 of 5\nSTAGE frames: 1 of 5 boxes\nSTAGE frames: 2 of 2 lists\nSTAGE kinds: 4 of 4\n"
        self.assertEqual(evidence.elsewhere(text, [{"stage": "rows"}]), {"frames": (3, 7)})


class FiredTests(unittest.TestCase):
    def test_how_often_the_changed_code_acted_is_counted_in_the_run(self):
        with tempfile.TemporaryDirectory() as room:
            run = Path(room) / "run.log"
            run.write_text("OFFLINE RUN x\n@@EVAL BEGIN a (1/3)\n[NEW] x\n[NEW] y\n@@EVAL BEGIN b (2/3)\nold\n@@EVAL BEGIN c (3/3)\n[NEW] z\n", encoding="utf-8")
            self.assertEqual(evidence.fired(run, ["[NEW]", "[NEVER]"]), ["FIRED [NEW]: 3 times in 2 of 3 tasks", "FIRED [NEVER]: 0 times in 0 of 3 tasks"])


if __name__ == "__main__":
    unittest.main()
