import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import checkouts, improvement_loop, loop_state  # noqa: E402

PAGES, FIND = "logis-center.pages", "louis-vision.find"


class Checkouts(unittest.TestCase):
    """Two sessions, two worktrees of the harness, the same loops."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.here, self.there = (Path(folder.name).resolve() / name for name in ("here", "there"))
        self.here.mkdir()
        self.git(self.here, "init", "-q")
        self.tracks = {key: loop_state.new_track(key, "rule") for key in (PAGES, FIND)}
        for key, track in self.tracks.items():
            loop_state.save(self.here / "loops", key, track)
        self.decide(self.here, "IL-001")
        self.git(self.here, "add", ".")
        self.git(self.here, "commit", "-qm", "start")
        self.git(self.here, "worktree", "add", "-q", "-b", "lane", str(self.there))

    def git(self, place, *args):
        subprocess.run(["git", "-C", str(place), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)

    def decide(self, place, loop_id):
        file = place / "ledger" / "improvement_loops.jsonl"
        file.parent.mkdir(exist_ok=True)
        with file.open("a", encoding="utf-8") as ledger:
            ledger.write(json.dumps({"loop_id": loop_id}) + "\n")

    def further(self, place):
        return checkouts.further(place / "loops", loop_state.load(place / "loops"), loop_state.STEPS)

    def test_who_is_further_with_an_axis_is_known_in_both(self):
        """One session closed a round, and the other was told to plan it."""
        self.assertEqual((self.further(self.here), self.further(self.there)), ({}, {}))
        track = loop_state.load(self.there / "loops")[PAGES]
        track["step"] = "plan"
        loop_state.save(self.there / "loops", PAGES, track)
        self.assertEqual((self.further(self.here), self.further(self.there)), ({PAGES: "lane is further with it (R001 plan)"}, {}))
        mine = loop_state.load(self.here / "loops")[PAGES]
        mine["history"].append({"round": "R001", "decision": "held"})
        loop_state.save(self.here / "loops", PAGES, mine)
        self.assertNotIn(PAGES, self.further(self.here), "a round closed here counts more than a step made there")

    def test_no_number_is_given_twice(self):
        self.decide(self.there, "IL-002")
        ledger = Path("ledger") / "improvement_loops.jsonl"
        self.assertEqual(improvement_loop.record_loop({"decision": "fix"}, change="c", ledger=self.here / ledger)["loop_id"], "IL-003")
        self.assertEqual(improvement_loop.record_loop({"decision": "fix"}, change="c", ledger=self.there / ledger)["loop_id"], "IL-004")

    def test_outside_of_a_repository_nobody_else_is_there(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(checkouts.elsewhere(Path(folder) / "loops"), {})
            self.assertEqual(checkouts.next_number(Path(folder) / "none.json", "M", 4), 5)


if __name__ == "__main__":
    unittest.main()
