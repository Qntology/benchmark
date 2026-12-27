import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, ROOT, LoopWorld, git  # noqa: E402

from benchloop import journey, loop_state, relay  # noqa: E402

PAGES, FIND, JUDGE = "logis-center.pages", "louis-vision.find", "premium-discount.judge"
LIB, LONELY = "crates/lc-read/src/lib.rs", "crates/lc-read/src/lonely.rs"
BETTER = "pub mod lonely;\n\npub fn read() {}\n\npub fn split() {\n    keeps();\n}\n\nfn keeps() {}\n"
PART = {"file": "eye.f32", "axis": PAGES, "stage": "read", "taught_by": "our world", "licence": "ours", "may_ship": True, "apart": "0 of 9", "read_by": f"{LIB}::fn read", "role": "main",
        "without": "the rule reads", "made_by": "teach.py", "tests": ["keeps"], "reaches": "only here", "scored_with": True, "decided": "before the rounds"}


class Journeys(LoopWorld):
    """How far an improvement got. The commits of these tests are made now, so what a round decided is dated now as well, not in the year of the other tests."""

    def merged(self, project="logis-center"):
        """What the project has now is what others can fetch."""
        git(self.repos[project], "update-ref", "refs/remotes/origin/main", "HEAD")

    def commit(self, files, subject="rows are split anew", project="logis-center", place=None):
        place = place or self.repos[project]
        for path, text in files.items():
            (place / path).parent.mkdir(parents=True, exist_ok=True)
            (place / path).write_text(text, encoding="utf-8")
        git(place, "add", ".")
        git(place, "commit", "-qm", subject)
        return git(place, "rev-parse", "HEAD").strip()

    def journeys(self):
        return journey.Journeys(self.world(), self.tracks)

    def card(self, key=PAGES):
        return json.loads((self.base / self.tracks[key]["round"]["card"]).read_text(encoding="utf-8"))

    def rows(self):
        return loop_state.next_actions(self.world(), self.tracks, [], now=NOW)

    # ---- what was changed without a round

    def test_work_that_no_round_has_measured_is_named(self):
        """Four commits of one night were in the code, and `next` spoke of other things."""
        before = git(self.repos["logis-center"], "rev-parse", "HEAD").strip()
        self.commit({LIB: BETTER})
        self.assertEqual(self.journeys().outside(), [], "without a main line nobody can say what is new")
        git(self.repos["logis-center"], "update-ref", "refs/remotes/origin/main", before)
        self.commit({"README.md": "words", "crates/lc-read/tests/all.rs": "fn t() {}\n"}, "words and a test")
        work, = self.journeys().outside()
        self.assertEqual((work.axis, work.stages, [commit.subject for commit in work.commits]), (PAGES, ("read", "split"), ["rows are split anew"]))
        self.assertEqual((self.rows()[0]["kind"], self.rows()[0]["axis"]), ("join", PAGES))
        self.merged()
        self.assertEqual(self.journeys().outside(), [], "before the ring has rested once, what is merged counts as known")
        git(self.repos["logis-center"], "update-ref", "refs/remotes/upstream/main", before)
        self.assertEqual(self.journeys().outside(), [], "what the user has on the main line of a fork is the user's own")
        (self.base / "harness").mkdir(exist_ok=True)
        (self.base / "harness/ring.jsonl").write_text(json.dumps({"turn": 1, "at": "2026-12-01T00:00:00+00:00", "versions": {"logis-center": before}}) + "\n", encoding="utf-8")
        self.assertEqual(len(self.journeys().outside()), 1, "a merge is no measurement")

    def test_a_change_made_without_a_round_goes_through_one(self):
        before = git(self.repos["logis-center"], "rev-parse", "HEAD").strip()
        self.merged()
        sha, track = self.commit({LIB: BETTER}), self.tracks[PAGES]
        self.assertIn(f"loop.py join {PAGES} --commits {sha[:8]}", self.rows()[0]["do"])
        self.assertEqual(loop_state.join(self.tracks, self.world(), PAGES, [sha[:8]]), "compare")
        change = self.card()["change"]
        self.assertEqual((change["files"], change["base_commit"], change["commits"], change["stage"]), ([LIB], before, [sha], ""), "two stages lie in this file, so somebody has to say which")
        self.assertEqual(self.journeys().outside(), [], "it is in hand now")
        said = "\n".join(loop_state.missing(track, self.world()))
        for about in ("nn: run an N:N scenario first", "claim: 'fix'", "change.stage must be a stage"):
            self.assertIn(about, said, "nothing is given to it for being there already")
        self.write_card(PAGES, claim="fix", weakness="w", dev={"unaffected": "w"}, change={**change, "stage": "split", "tests": ["keeps"], "fires": ["keeps"]},
                        nn=self.log("before.log", read=(5, 5), split=(1, 2)), nn_after=self.log("after.log", read=(5, 5), split=(2, 2)))
        self.assertEqual(self.advance(PAGES), "decide")
        row = {"loop_id": "IL-036", "decision": "fix", "created_at": datetime.now(timezone.utc).isoformat(), "round": {"card": track["round"]["card"], "stage": "split", "files": [LIB]}}
        (self.base / "ledger").mkdir(exist_ok=True)
        (self.base / "ledger/improvement_loops.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=["IL-036: rows"]))
        self.assertEqual([self.advance(PAGES), self.advance(PAGES)], ["close", "scenario"])
        self.assertEqual((track["history"][-1]["held_by"], track["history"][-1]["commits"]), (sha, [sha]))
        way, = self.journeys().ways()
        self.assertEqual((way.loop_id, way.held_by, [(stop.station, stop.who) for stop in way.missing]), ("IL-036", sha, [("main", journey.USER)]))
        self.assertEqual(self.journeys().outside(), [], "it belongs to a decision now")
        self.merged()
        self.assertEqual(self.journeys().ways()[0].missing, (), "all the way")

    def test_only_what_can_be_measured_here_is_joined(self):
        self.merged()
        window = self.commit({"apps/desktop/src/lib.rs": "pub fn run() {\n    lc_read::read();\n}\n"}, "the window")
        for names, about in (([], "none was named"), (["abcdef1"], "git does not know"), ([window], f"none of these files belongs to {PAGES}")):
            self.stops(about, loop_state.join, self.tracks, self.world(), PAGES, names)
        there = self.repos["logis-center"].parent / "elsewhere"
        git(self.repos["logis-center"], "worktree", "add", "-q", "-b", "other", str(there))
        sha = self.commit({LIB: BETTER}, "there", place=there)
        found = {work.axis: work.branches for work in self.journeys().outside()}
        self.assertEqual(found[PAGES], ("other",), "work goes on in every checkout, not only in the one of the profile")
        self.stops("does not hold", loop_state.join, self.tracks, self.world(), PAGES, [sha])
        self.stops("the layer is one of rule, sds, distill", loop_state.join, self.tracks, self.world(), PAGES, [window], "magic")
        self.tracks[PAGES]["step"] = "change"
        self.stops("Finish this round", loop_state.join, self.tracks, self.world(), PAGES, [window])

    def test_the_run_from_before_the_change_is_taken_along(self):
        self.write_card(PAGES, nn=self.log("old.log", read=(5, 5), split=(1, 2)))
        self.assertEqual(self.advance(PAGES), "plan")
        os.utime(self.base / "old.log", (1000, 1000))
        sha = self.commit({LIB: BETTER})
        loop_state.join(self.tracks, self.world(), PAGES, [sha])
        self.assertEqual((self.card()["nn"]["log"], "nn_after" in self.card()), ("old.log", False))

    def test_what_the_same_commit_changed_elsewhere_is_looked_at_there(self):
        """The commit of the locator also gave the encoder a new function. The round of one axis judges its own files; the other one was never asked."""
        twin = "logis-center.twin"

        def split(profile):
            profile["axes"]["pages"]["paths"] = [LIB]
            profile["axes"]["twin"] = {**profile["axes"]["pages"], "flow": [{"stage": "body", "code": f"{LONELY}::fn body", "does": "d"}], "paths": [LONELY], "relies_on": [], "benchmarks": []}
        self.edit_profile("logis-center", split)
        self.tracks[twin] = loop_state.new_track(twin, "rule")
        sha = self.commit({LIB: BETTER, LONELY: "pub fn body() {\n    inner();\n    inner();\n}\n\nfn inner() {}\n"})
        loop_state.join(self.tracks, self.world(), PAGES, [sha])
        self.assertEqual((self.card()["change"]["files"], [sha[:8] in call["because"] for call in self.tracks[twin]["recheck"]]), ([LIB], [True]))

    def test_what_did_not_help_has_to_leave_the_code_again(self):
        self.merged()
        sha = self.commit({LIB: BETTER})
        loop_state.join(self.tracks, self.world(), PAGES, [sha])
        loop_state.fail(self.tracks[PAGES], self.world(), "it changes nothing", NOW)
        work, = self.journeys().outside()
        self.assertEqual((work.dropped, "take it back" in str(work)), ((sha,), True))
        self.assertNotIn("loop.py join", next(row for row in self.rows() if row["kind"] == "join")["do"], "nobody measures it a second time")
        git(self.repos["logis-center"], "revert", "--no-edit", sha)
        self.assertEqual(self.journeys().outside(), [], "it was taken back")

    # ---- where a score and an app part

    def test_a_score_made_with_what_no_user_has_is_a_loose_end(self):
        """The player of louis-vision was measured with eyes that the app of nobody else can open."""
        loop_state.save(self.base / "harness", "parts", [PART])
        loose, = self.journeys().unconnected()
        self.assertEqual((loose.axis, loose.stage, loose.about), (PAGES, "read", ("eye.f32",)))
        self.assertIn("the rule reads", loose.do, "what a user gets instead")
        self.assertEqual((self.rows()[0]["kind"], self.rows()[0]["axis"]), ("connect", PAGES))
        self.tracks[JUDGE]["step"] = "plan"
        self.assertEqual([row["axis"] for row in self.rows()[:2]], [JUDGE, PAGES], "an open round is finished first")
        for other in ({"scored_with": False}, {"reaches": "program"}, {"decided": "후보"}):
            loop_state.save(self.base / "harness", "parts", [{**PART, **other}])
            self.assertEqual(self.journeys().unconnected(), [], other)

    def bench(self, state, stage="split", **more):
        loop_state.save(self.base / "benchmarks", "joined", {"axis": PAGES, "legs": [{"axis": PAGES, "stage": stage, "truth": "t", "state": state, "call": LIB}], **more})
        return [(loose.stage, loose.about, loose.do) for loose in self.journeys().unconnected()]

    def test_a_score_that_rises_without_an_app_is_a_loose_end(self):
        """The choice of the main text got better for days, called by an example, and nothing said that no app has it."""
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"].append({"stage": "body", "code": f"{LONELY}::fn body", "does": "d", "wire_at": f"{LIB}::fn split"}))
        (stage, about, do), = self.bench(relay.CALLED, "body")
        self.assertEqual((stage, about), ("body", ("joined.1",)))
        self.assertIn("its score rises and no app gets better", do)
        self.assertIn(f"it belongs at {LIB}::fn split", do)
        self.assertIn("only a test program answers", self.bench(relay.TEST, "body")[0][2])
        self.assertEqual(self.bench(relay.TEST, "body", no_app="nobody presses buttons"), [])
        self.assertIn("joined: no app does this work yet (nobody presses buttons)", "\n".join(self.journeys().for_the_user()))
        self.assertEqual(self.bench(relay.APP), [])

    def test_the_way_of_the_app_is_measured_beside_the_one_of_the_benchmark(self):
        """The benchmark handed over the whole page, the app what its own cleaning had left of it: 0.774 and 0.695 for the same function."""
        self.assertIn("what it hands over and its settings may be others", self.bench(relay.CALLED)[0][2])
        ways = {"whole page": {"legs": ["joined.1"]}, "as the app does it": {"legs": ["joined.1"], "app": True}}
        self.assertEqual(self.bench(relay.CALLED, ways=ways), [])

    def test_a_stage_no_app_calls_is_named_whatever_fails_before_it(self):
        """The first stage always failed a little, so nobody heard for days that the later ones never run."""
        self.assertEqual(self.journeys().lonely(JUDGE), ["slices"])
        self.write_card(JUDGE, nn=self.log("nn.log", gain=(1, 2), slices=(1, 1)))
        self.assertEqual((self.advance(JUDGE), self.tracks[JUDGE]["broken"][0]), ("plan", "gain"))
        self.assertIn("No app calls slices", next(row for row in self.rows() if row["axis"] == JUDGE)["do"])
        self.edit_profile("premium-discount", lambda profile: profile["axes"]["judge"]["flow"][1].update(asks_user="which slices count?"))
        self.assertEqual(self.journeys().lonely(JUDGE), [])
        self.assertIn(f"{JUDGE} · slices: which slices count?", self.journeys().for_the_user())

    def test_what_the_user_decides_does_not_stand_before_what_can_be_done(self):
        self.merged()
        self.commit({LIB: BETTER})
        rows = self.rows()
        theirs = [number for number, row in enumerate(rows) if row["kind"] == "user"]
        self.assertIn("1 commit without a decision, only on this machine", rows[theirs[0]]["do"])
        self.assertGreater(theirs[0], max(number for number, row in enumerate(rows) if row["kind"] in ("join", "step")))

    def test_the_real_projects_can_be_followed(self):
        world = loop_state.World(ROOT)
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        told = journey.Journeys(world, loop_state.load(ROOT / "loops"))
        self.assertIn("improvements since the ring rested last", told.report()[0])
        self.assertLessEqual(told.numbers()["arrived"], told.numbers()["in_app"])


if __name__ == "__main__":
    unittest.main()
