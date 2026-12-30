import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import ROOT, LoopWorld, git  # noqa: E402

from benchloop import harness, learned_parts, loop_state  # noqa: E402

PAGES, LIB, FILE = "logis-center.pages", "crates/lc-read/src/lib.rs", "crates/lc-read/assets/eye.f32"
CARRIES = 'pub mod lonely;\n\npub fn read() -> &\'static [u8] {\n    include_bytes!("../assets/eye.f32")\n}\n\npub fn split() {}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn says_the_same_as_where_it_was_taught() {}\n}\n'
PART = {"file": FILE, "axis": PAGES, "stage": "read", "taught_by": "our world", "licence": "ours", "may_ship": True, "apart": "0 of 9", "read_by": f"{LIB}::pub fn read", "role": "main",
        "without": "the rule reads", "made_by": "teach.py", "tests": ["says_the_same_as_where_it_was_taught"], "reaches": "program", "decided": "IL-001", "measured": {"rule": 0.5, "main": 0.7, "helper": 0.6}}


class LearnedParts(LoopWorld):
    def setUp(self):
        super().setUp()
        repo = self.repos["logis-center"]
        (repo / FILE).parent.mkdir(parents=True)
        (repo / FILE).write_bytes(b"\0\0\0\0")
        (repo / LIB).write_text(CARRIES, encoding="utf-8")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "a part")
        (self.base / "ledger").mkdir(exist_ok=True)
        (self.base / "ledger/improvement_loops.jsonl").write_text(json.dumps({"loop_id": "IL-001", "decision": "adopt"}) + "\n", encoding="utf-8")

    def register(self, **other):
        loop_state.save(self.base / "harness", "parts", [{**PART, **other}])
        return "\n".join(learned_parts.problems(self.world()))

    def test_nothing_learned_is_built_into_a_program_without_a_word(self):
        """A table of numbers decides, and nobody can read in it what taught it or what happens without it."""
        said = learned_parts.problems(self.world())
        self.assertEqual(len(said), 1)
        self.assertIn(f"{LIB} carries eye.f32 inside the program", said[0])
        self.assertIn(said[0], harness.wrong(self.world(), self.tracks), "it stands before every project")
        self.assertEqual(self.register(), "")

    def test_what_a_program_carries_is_in_a_commit(self):
        """The eyes and ears of the battle player lay on this machine only: the ignore list of louis-vision names every *.safetensors."""
        repo = self.repos["logis-center"]
        git(repo, "rm", "-q", "--cached", FILE)
        self.assertIn(f"{LIB} carries {FILE} inside the program, and it is in no commit", self.register())
        git(repo, "add", FILE)
        self.assertEqual(self.register(), "")

    def test_what_the_register_says_has_to_be_so(self):
        for other, about in (({"taught_by": ""}, "say taught_by"), ({"apart": None}, "say apart"), ({"stage": "nowhere"}, "is not a stage of a profile"), ({"reaches": "somehow"}, "reaches is one of"),
                             ({"read_by": f"{LIB}::pub fn gone"}, "read_by: pub fn gone does not occur"), ({"role": "boss"}, "role is main or helper"),
                             ({"file": "crates/lc-read/assets/gone.f32"}, "the file is not in the project"), ({"tests": ["no_such_test"]}, "the project has no test no_such_test"),
                             ({"decided": "IL-002"}, "IL-002 was not adopted in the ledger"), ({"reaches": "download", "from": "Somebody/heads@1"}, "so nobody downloads it")):
            self.assertIn(about, self.register(**other), other)

    def test_what_may_not_be_given_away_reaches_nobody(self):
        """A head was adopted that had learned from texts under another licence. The score was written down, and no app that people install could have it."""
        self.assertIn("does not allow to give away what was learned from it", self.register(may_ship=False, licence="for research"))
        self.assertEqual(self.register(may_ship=False, licence="for research", reaches="only here", scored_with=False), "")

    def test_the_better_one_decides(self):
        """The rule alone, the part alone, and the part where the rule is unsure: whichever was best has the word."""
        self.assertIn("helper measured better than main", self.register(measured={"rule": 0.5, "main": 0.6, "helper": 0.7}))
        self.assertIn("rule measured better than helper", self.register(role="helper", measured={"rule": 0.8, "main": 0.6, "helper": 0.7}))
        self.assertEqual(self.register(role="helper", measured={"rule": 0.5, "main": 0.6, "helper": 0.7}), "")
        self.register(measured={"main": 0.7})
        self.assertIn("nobody has measured eye.f32 against the rule alone", "\n".join(learned_parts.blind_spots(self.world())))

    def test_other_weights_under_the_same_name_do_not_keep_the_numbers(self):
        """The eye that was shipped stood there with the numbers of the eye before it, and as a text they would have stopped the harness on the day it was decided."""
        for decided, reaches in (("IL-001", "program"), ("후보", "only here")):
            said = {"decided": decided, "reaches": reaches}
            self.assertEqual(self.register(sha256="df3f6198", **said), "")
            self.assertIn("the file in the project is another one than 02deb03c", self.register(sha256="02deb03c", **said))
            self.assertIn("measured is a table", self.register(measured="people 368 of 498", **said))

    def test_a_sense_is_measured_in_the_matches_of_the_one_who_uses_it(self):
        """In the looks it was taught with the marks lay on somebody, as the teacher knew where to look. In its own matches nine of ten people it named were none."""
        with mock.patch.multiple(learned_parts, CHOOSES_ITS_LOOKS=(PAGES,), SENSES=re.compile("read")):
            self.assertIn("say own_play", self.register(scored_with=True))
            self.assertEqual(self.register(scored_with=True, own_play="339 of 1447 people in 32 matches"), "")
            self.assertEqual(self.register(scored_with=True, role="helper", measured={"rule": 0.5, "helper": 0.6}), "", "it decides nothing by itself")

    def test_a_candidate_only_says_what_taught_it(self):
        few = {key: PART[key] for key in ("file", "axis", "stage", "taught_by", "licence", "apart")}
        loop_state.save(self.base / "harness", "parts", [{**few, "decided": "후보", "reaches": "only here"}])
        self.assertEqual(learned_parts.problems(self.world()), [])
        loop_state.save(self.base / "harness", "parts", [{**few, "decided": "후보", "reaches": "program", "may_ship": True}])
        self.assertIn("it is not decided yet, so no user has it", learned_parts.problems(self.world())[0])

    def test_a_round_that_lets_something_learned_decide_shows_what_it_is(self):
        self.register()
        self.assertIn("name the learned part", learned_parts.check({}, self.base)[0])
        self.assertEqual(learned_parts.check({"no_part": "only the rule of when to ask was changed"}, self.base), [])
        self.assertEqual(learned_parts.check({"part": FILE}, self.base), [], "before the change is measured the register is enough")
        good = "test tests::says_the_same_as_where_it_was_taught ... ok\n"
        self.assertEqual(learned_parts.check({"part": FILE}, self.base, good), [])
        self.assertIn("nobody knows whether the program answers as the place where it was taught", learned_parts.check({"part": FILE}, self.base, "")[0])
        self.register(reaches="only here", scored_with=True)
        self.assertIn("no user gets what was measured", learned_parts.check({"part": FILE}, self.base, good)[0])
        self.assertEqual(learned_parts.check({"part": FILE, "only_here": "the user decides about publishing it"}, self.base, good), [])

    def test_the_real_parts_are_described(self):
        world = loop_state.World(ROOT)
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        self.assertEqual(learned_parts.problems(world), [])


if __name__ == "__main__":
    unittest.main()
