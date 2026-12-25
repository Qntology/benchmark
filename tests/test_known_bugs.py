"""Bugs a project has written down itself, in tests that sleep."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import LoopWorld, git  # noqa: E402

from benchloop import known_bugs  # noqa: E402

TESTS = """//! `#[ignore = "BUG(Bn): ..."]` says what is meant and fails until it is repaired.
#[test]
#[ignore = "BUG(B7): split cuts the last row"]
fn split_keeps_the_last_row() {}

#[test]
#[ignore = "BUG(B9): the sky is green"]
fn the_sky_is_blue() {}

#[test]
#[ignore = "needs a graphics card"]
fn slow() {}
"""


class KnownBugsTests(LoopWorld):
    def test_a_bug_in_a_sleeping_test_is_shown_to_the_axis_its_code_belongs_to(self):
        self.assertEqual(known_bugs.blind_spots(known_bugs.known(self.world())), [])
        file = self.repos["logis-center"] / "crates/lc-read/tests/bugs.rs"
        file.parent.mkdir(parents=True)
        file.write_text(TESTS, encoding="utf-8")
        git(self.repos["logis-center"], "add", ".")
        world = self.world()
        found = known_bugs.known(world)
        self.assertEqual([(bug["id"], bug["files"], bug["axes"]) for bug in found["logis-center"]],
                         [("B7", ["crates/lc-read/src/lib.rs"], ["logis-center.pages"]), ("B9", [], [])], "a comment and a test that waits for something else are no bugs")
        self.assertEqual(known_bugs.lines(world, "logis-center.pages"), ["  written down as broken: B7 split cuts the last row (crates/lc-read/tests/bugs.rs:3)"])
        self.assertEqual(known_bugs.lines(world, "louis-vision.find"), [])
        self.assertEqual(known_bugs.blind_spots(found), ["logis-center: 2 bugs are written down in tests that sleep, and no scenario shows them: pages 1, no axis 1"])


if __name__ == "__main__":
    unittest.main()
