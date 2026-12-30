import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, ROOT, LoopWorld, later  # noqa: E402

from benchloop import harness, loop_state  # noqa: E402


class Harness(LoopWorld):
    def miss(self, guard):
        loop_state.save(self.base / "harness", "misses", [{"id": "M-01", "what": "x", "found_by": "user", "guard": guard}])

    def turn(self, n):
        """Every project had a turn, and the scenarios checked n things."""
        for track in self.tracks.values():
            track["turn"] = later(days=n).isoformat()
            track["seen"] = {"level": 1, "stages": {"read": [n, n]}, "log": "x"}

    def test_other_line_ends_are_no_change_of_the_harness(self):
        file = self.base / "src" / "code.py"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"a = 1\nb = 2\n")
        before = harness.code_of(self.base)
        file.write_bytes(b"a = 1\r\nb = 2\r\n")
        self.assertEqual(harness.code_of(self.base), before)
        file.write_bytes(b"a = 1\r\nb = 3\r\n")
        self.assertNotEqual(harness.code_of(self.base), before)

    def test_a_miss_is_a_debt_until_a_test_keeps_it_away(self):
        (self.base / "tests").mkdir()
        (self.base / "tests/test_x.py").write_text("def test_it():\n    pass\n", encoding="utf-8")
        for guard in (None, "tests/test_x.py::test_other", "tests/gone.py::test_it", "src/x.py::test_it"):
            self.miss(guard)
            self.assertIn("M-01 has no test yet", harness.wrong(self.world(), self.tracks)[0])
        self.miss("tests/test_x.py::test_it")
        self.assertEqual(harness.wrong(self.world(), self.tracks), [])

    def test_red_tests_of_the_harness_come_first(self):
        for folder, text in (("src", "x = 1\n"), ("tests", "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n")):
            (self.base / folder).mkdir()
            (self.base / folder / "test_it.py").write_text(text, encoding="utf-8")
        self.assertIn("loop.py test", harness.wrong(self.world(), self.tracks)[0])
        self.assertEqual(harness.run_tests(self.base)["failed"], ["test_a in tests.test_it.T.test_a"])
        self.assertIn("1 of the harness's own tests fail", harness.wrong(self.world(), self.tracks)[0])
        (self.base / "tests/test_it.py").write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n", encoding="utf-8")
        self.assertEqual((harness.run_tests(self.base)["ran"], harness.wrong(self.world(), self.tracks)), (1, []))
        (self.base / "src/test_it.py").write_text("x = 2\n", encoding="utf-8")
        self.assertIn("the harness changed since its tests ran", harness.wrong(self.world(), self.tracks)[0])

    def test_a_test_that_is_red_only_beside_others_is_named_and_does_not_stop_the_harness(self):
        (self.base / "tests").mkdir()
        (self.base / "tests/test_it.py").write_text("import pathlib\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_busy(self):\n        was = pathlib.Path('was')\n        first = not was.exists()\n"
                                                    "        was.touch()\n        self.assertFalse(first)\n\n    def test_wrong(self):\n        self.fail()\n", encoding="utf-8")
        row = harness.run_tests(self.base)
        self.assertEqual((row["failed"], row["red_beside_others"]), (["test_wrong in tests.test_it.T.test_wrong"], ["test_busy in tests.test_it.T.test_busy"]))

    def test_a_slow_module_is_cut_into_its_tests_and_none_is_lost(self):
        """The tests ran in four fixed parts, and the longest part kept everybody waiting for 103 seconds."""
        one = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n\n    def test_b(self):\n        self.fail()\n"
        for name, text in {"slow": one, "quick": one, "shared": one.replace("    def test_a", "    @classmethod\n    def setUpClass(cls):\n        pass\n\n    def test_a", 1), "none": ""}.items():
            loop_state.save(self.base / "tests", "folder", {})
            (self.base / f"tests/test_{name}.py").write_text(text, encoding="utf-8")
        pieces = harness.test_pieces(self.base, {"test_slow": 30.0, "test_shared": 40.0, "test_quick": 1.0})
        self.assertEqual(pieces[:4], [["tests.test_shared"], ["tests.test_slow.T.test_a"], ["tests.test_slow.T.test_b"], ["tests.test_quick"]])
        loop_state.save(self.base / "harness", "tests", {"seconds": {"test_slow": 30.0}})
        row = harness.run_tests(self.base)
        self.assertEqual((row["ran"], len(row["failed"]), "test_b in tests.test_slow.T.test_b" in row["failed"]), (6, 3, True))

    def test_an_axis_without_a_loop_is_noticed(self):
        self.tracks.pop("louis-vision.find")
        self.assertIn("loop.py start louis-vision.find", harness.wrong(self.world(), self.tracks)[0])

    def test_after_every_project_had_its_turn_the_harness_has_to_be_better(self):
        self.assertFalse(harness.review_due(self.world(), self.tracks))
        self.turn(1)
        self.assertIn("loop.py review", harness.wrong(self.world(), self.tracks)[0])
        self.assertEqual(harness.review(self.world(), self.tracks, "first look", later(days=1, hours=1))["cycle"], 1)
        self.assertEqual(harness.wrong(self.world(), self.tracks), [])
        self.tracks["louis-vision.find"]["turn"] = later(days=2).isoformat()
        self.assertFalse(harness.review_due(self.world(), self.tracks))
        for track in self.tracks.values():
            track["turn"] = later(days=2).isoformat()
        self.stops("nothing about the harness got better", harness.review, self.world(), self.tracks, "nothing", later(days=3))
        self.turn(2)
        self.assertEqual(harness.review(self.world(), self.tracks, "more checks", later(days=3))["rose"], ["checks"])

    def test_the_dark_does_not_stay_for_two_cycles(self):
        """One more check of what is seen already was enough for a review, while twelve stages that an app uses were measured by nobody."""
        for cycle in range(1, 5):
            for track in self.tracks.values():
                track["turn"] = later(days=2 * cycle).isoformat()
            self.tracks["logis-center.pages"]["seen"] = {"level": 1, "stages": {"read": [1, cycle + 1]}, "log": "x"}
            if cycle < 3:
                harness.review(self.world(), self.tracks, "one more check", later(days=2 * cycle, hours=1))
        self.stops("for two cycles no stage became visible.*(?s:.)*logis-center.pages split", harness.review, self.world(), self.tracks, "one more check", later(days=9))
        self.tracks["louis-vision.find"]["parked"] = {"waits_for": "user", "why": "w"}
        self.assertNotIn("louis-vision.find look", harness.unseen(self.world(), self.tracks), "nobody here can light what waits for the user")
        self.tracks["louis-vision.find"].pop("parked")
        self.tracks["logis-center.pages"]["seen"]["stages"]["split"] = [1, 1]
        self.assertIn("measured", harness.review(self.world(), self.tracks, "one stage more", later(days=9))["rose"])

    def test_what_cannot_be_seen_is_listed(self):
        self.tracks["logis-center.pages"]["seen"] = {"level": 1, "stages": {"read": [2, 2], "split": [2, 2]}, "log": "x"}
        spots = "\n".join(harness.blind_spots(self.world(), self.tracks))
        self.assertIn("premium-discount.judge: no app reaches slices; not measured: gain, slices", spots)
        self.assertIn("logis-center.pages: everything passes, a harder scenario is needed", spots)
        numbers = harness.numbers(self.world(), self.tracks)
        self.assertEqual((numbers["stages"], numbers["reached"], numbers["measured"], numbers["checks"]), (6, 5, 2, 4))

    def test_a_level_from_before_the_model_changed_says_nothing(self):
        def change(profile):
            profile["models"] = [{"name": "New", "original": "a/new", "since": "2026-12-03"}, {"name": "Old", "original": "a/old", "since": "2026-01-01"}]
            profile["axes"]["pages"]["learned"] = ["저장소 기록(2026-11-12): MRR 0.961", "IL-001: 2020-01-01 is no record"]
        self.edit_profile("logis-center", change)
        spots = lambda: "\n".join(harness.blind_spots(self.world(), self.tracks))  # noqa: E731
        self.assertIn("its level is from 2026-11-12, New came on 2026-12-03: measure it again", spots())
        self.tracks["logis-center.pages"]["seen"] = {"level": 1, "stages": {"read": [1, 2]}, "log": "x", "at": "2026-12-01T10:00:00+00:00"}
        self.assertIn("its level is from 2026-12-01", spots())
        self.tracks["logis-center.pages"]["seen"]["at"] = "2026-12-24T10:00:00+00:00"
        self.assertNotIn("its level is from", spots())

    def test_every_real_miss_has_its_test(self):
        for miss in json.loads((ROOT / "harness/misses.json").read_text(encoding="utf-8")):
            self.assertTrue(harness.guarded(miss, ROOT), miss["id"])
            self.assertIn(miss["found_by"], harness.FOUND_BY)


if __name__ == "__main__":
    unittest.main()
