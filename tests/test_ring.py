import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, LoopWorld, git, later  # noqa: E402

from benchloop import improvement_loop, loop_state, ring  # noqa: E402
from benchloop.scenario_run import sha256  # noqa: E402

JUDGE, FIND, PAGES = "premium-discount.judge", "louis-vision.find", "logis-center.pages"


class RingTests(LoopWorld):
    def close_the_circle(self):
        """premium-discount gets an app that borrows the eye of louis-vision, which borrows its measures."""
        repo = self.repos["premium-discount"]
        for path, text in {"apps/desktop/Cargo.toml": '[package]\nname = "pd-app"\n[dependencies]\nlv-see = "0"\n', "apps/desktop/src/lib.rs": "pub fn run() {\n    meaning();\n}\n\npub fn meaning() {\n    lv_see::find();\n}\n"}.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text, encoding="utf-8")
        axis = {"name": "n", "ability": "a", "only_here": "o", "flow": [{"stage": "ask", "code": "apps/desktop/src/lib.rs::fn run", "does": "d"}, {"stage": "mean", "code": "apps/desktop/src/lib.rs::fn meaning", "does": "d"}],
                "paths": ["apps/desktop/"], "relies_on": [FIND], "scenario": {"family": "f", "command": "c", "harder": ["h"]}, "benchmarks": [], "levers": {"rule": "r", "sds": None, "distill": None, "local-model": None}, "learned": []}
        self.edit_profile("premium-discount", lambda profile: profile["axes"].update(meaning=axis))
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "an app")

    def problems(self):
        return "\n".join(ring.problems(self.world()))

    def test_projects_may_be_a_circle_because_their_crates_are_not(self):
        self.close_the_circle()
        world = self.world()
        known = ring.crates(world)
        self.assertEqual(known.circles(), [("louis-vision", "premium-discount")])
        self.assertEqual({key: ring.axis_level(world, known, key) for key in world.axes}, {JUDGE: 0, FIND: 1, "premium-discount.meaning": 2, PAGES: 1})
        self.assertEqual(self.problems(), "")

    def test_the_axes_are_no_circle(self):
        self.edit_profile("premium-discount", lambda profile: profile["axes"]["judge"].update(relies_on=[PAGES]))
        self.assertIn("a circle would never come to rest", self.problems())
        self.edit_profile("premium-discount", lambda profile: profile["axes"]["judge"].update(relies_on=[FIND]))
        self.assertIn(f"{JUDGE} is said to stand on {FIND}, but in the code it is the other way round: lv-see uses pd-judge", self.problems())

    def test_what_one_project_lends_to_another_has_somebody_who_answers_for_it(self):
        self.edit_profile("louis-vision", lambda profile: profile["axes"]["find"].update(paths=["crates/other/"]))
        self.assertIn("louis-vision lends lv-see to logis-center, and no axis answers for it", self.problems())
        self.edit_profile("louis-vision", lambda profile: profile.update(lends={"lv-see": {"seen_in": FIND, "why": ""}, "gone": {"seen_in": "x", "why": "w"}}))
        said = self.problems()
        for about in ("lends.lv-see: name an axis in seen_in and say in why", "lends: gone is lent to nobody", "lends.gone: name an axis"):
            self.assertIn(about, said)
        self.edit_profile("louis-vision", lambda profile: profile.update(lends={"lv-see": {"seen_in": FIND, "why": "it only counts"}}))
        self.assertEqual(self.problems(), "")

    def pinned(self):
        """louis-vision names the version of premium-discount it was built with."""
        head = git(self.repos["premium-discount"], "rev-parse", "HEAD").strip()
        with (self.repos["louis-vision"] / "crates/lv-see/Cargo.toml").open("a", encoding="utf-8") as file:
            file.write(f'pd-pin = {{ git = "https://github.com/Qntology/premium-discount", rev = "{head}" }}\n')
        git(self.repos["louis-vision"], "add", ".")
        git(self.repos["louis-vision"], "commit", "-qm", "pin")

    def merge(self, path, text):
        file = self.repos["premium-discount"] / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        git(self.repos["premium-discount"], "add", ".")
        git(self.repos["premium-discount"], "commit", "-qm", "later")

    def test_a_pin_is_behind_only_when_code_it_uses_was_changed(self):
        self.pinned()
        self.merge("README.md", "words")
        self.merge("crates/pd-judge/tests/more.rs", "fn t() {}")
        self.merge("crates/pd-lonely/Cargo.toml", '[package]\nname = "pd-lonely"\n')
        self.assertEqual(ring.behind(self.world()), [], "documents, tests and crates nobody borrows")
        self.merge("crates/pd-judge/src/lib.rs", "pub fn gain(x: f64) -> bool {\n    x > 0.1\n}\n\npub fn slices(x: f64) -> bool {\n    gain(x)\n}\n")
        self.assertEqual(ring.behind(self.world()), [("louis-vision", "premium-discount", ["pd-judge"])])
        first = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)[0]
        self.assertEqual((first["kind"], first["axis"]), ("ring", "louis-vision"))
        self.assertIn("raise its pins", first["do"])

    def test_a_failure_does_not_come_back_to_where_it_has_been(self):
        self.tracks[PAGES]["inbox"] = [{"from": "bench.3", "what": "w", "since": NOW.isoformat(), "check": None, "trail": ["bench.3"]}]
        world = self.world()
        loop_state.hand_over(self.tracks, world, PAGES, FIND, "the eye does not see it", NOW)
        item = self.tracks[FIND]["inbox"][0]
        self.assertEqual(item["trail"], ["bench.3", PAGES])
        with self.assertRaisesRegex(loop_state.Blocked, "bench.3 -> logis-center.pages -> louis-vision.find -> logis-center.pages. It belongs to neither alone"):
            loop_state.hand_over(self.tracks, world, FIND, PAGES, "it is cut there", NOW)
        loop_state.hand_over(self.tracks, world, FIND, JUDGE, "the measure is off", NOW)
        self.assertEqual(self.tracks[JUDGE]["inbox"][0]["trail"], ["bench.3", PAGES, FIND])

    def test_which_failure_is_handed_on_has_to_be_said_when_there_are_several(self):
        self.tracks[PAGES]["inbox"] = [{"from": name, "what": "w", "since": NOW.isoformat(), "check": None, "trail": [name]} for name in ("bench.1", "bench.3")]
        world = self.world()
        with self.assertRaisesRegex(loop_state.Blocked, "--about which of these"):
            loop_state.hand_over(self.tracks, world, PAGES, FIND, "x", NOW)
        with self.assertRaisesRegex(loop_state.Blocked, "nothing from bench.9"):
            loop_state.hand_over(self.tracks, world, PAGES, FIND, "x", NOW, "bench.9")
        loop_state.hand_over(self.tracks, world, PAGES, FIND, "x", NOW, "bench.3")
        loop_state.hand_over(self.tracks, world, PAGES, FIND, "y", NOW, "nothing")
        self.assertEqual([item["trail"] for item in self.tracks[FIND]["inbox"]], [["bench.3", PAGES], [PAGES]])

    def test_what_was_handed_down_is_remembered_after_the_scenario_took_it_in(self):
        self.tracks[PAGES]["inbox"] = [{"from": "bench.3", "what": "w", "since": NOW.isoformat(), "check": "read", "trail": ["bench.3"]}]
        self.write_card(PAGES, nn=self.log("a.log", read=(1, 2), split=(1, 1)))
        self.assertEqual(self.advance(PAGES), "plan")
        self.assertEqual((self.tracks[PAGES]["inbox"], self.tracks[PAGES]["round"]["for"]), ([], [{"from": "bench.3", "trail": ["bench.3"]}]))
        loop_state.hand_over(self.tracks, self.world(), PAGES, FIND, "the eye does not see it", NOW)
        self.assertEqual(self.tracks[FIND]["inbox"][0]["trail"], ["bench.3", PAGES])

    def test_a_ring_that_turns_in_place_stops(self):
        for number in range(1, ring.AROUND + 2):
            self.tracks[JUDGE]["history"] = [{"round": f"R{number:03d}", "decision": "fix", "loop_id": f"IL-{number}", "stage": "gain", "new_answers": True}]
            self.assertNotIn("parked", self.tracks[FIND], f"after {number - 1} looks")
            loop_state.spread(self.tracks, self.world(), JUDGE, later(days=number))
        self.assertIn("the ring turns in place", self.tracks[FIND]["parked"]["why"])

    def decided(self, loop_id, when):
        row = {"schema": "improvement_loop_v1", "loop_id": loop_id, "decision": "fix", "created_at": when.isoformat(), "probe": "nn:x", "project": "logis-center"}
        file = self.base / "ledger" / "improvement_loops.jsonl"
        file.parent.mkdir(exist_ok=True)
        with file.open("a", encoding="utf-8") as ledger:
            ledger.write(json.dumps(row) + "\n")

    def test_a_turn_is_closed_when_the_ring_rests_and_nothing_got_worse(self):
        judge = self.base / "judge.exe"
        judge.write_bytes(b"yesterday")
        with self.assertRaisesRegex(ValueError, "nothing changed since the last turn"):
            ring.close(self.world(), self.tracks, "l", judge, NOW)
        self.decided("IL-1", NOW)
        self.tracks[PAGES]["recheck"] = [{"because": "IL-1", "since": NOW.isoformat()}]
        with self.assertRaisesRegex(ValueError, "does not rest yet"):
            ring.close(self.world(), self.tracks, "l", judge, NOW)
        self.tracks[PAGES].update(recheck=[], seen={"level": 1, "stages": {"read": [9, 10]}, "log": "x", "at": ""}, around=["IL-1"])
        row = ring.close(self.world(), self.tracks, "what it taught", judge, later(days=1))
        self.assertEqual((row["turn"], row["changes"], row["judge"]), (1, ["IL-1"], sha256(judge)))
        self.assertNotIn("around", self.tracks[PAGES])
        self.assertEqual(ring.state(self.world(), self.tracks)["changes"], [], "the next turn begins")
        self.decided("IL-2", later(days=2))
        self.tracks[PAGES]["seen"]["stages"]["read"] = [8, 10]
        with self.assertRaisesRegex(ValueError, "worse than when the ring rested last:\nlogis-center.pages read: 9 -> 8 of 10"):
            ring.close(self.world(), self.tracks, "l", judge, later(days=3))

    def test_the_measure_does_not_change_together_with_what_it_measures(self):
        judge = self.base / "judge.exe"
        judge.write_bytes(b"yesterday")
        self.assertEqual(ring.both_judges(self.base, judge), [judge], "before the first turn is closed there is only one")
        self.decided("IL-1", NOW)
        ring.close(self.world(), self.tracks, "l", judge, later(days=1))
        self.assertEqual(ring.both_judges(self.base, judge), [judge], "the same judge is asked once")
        judge.write_bytes(b"today, more generous")
        today, before = ring.both_judges(self.base, judge)
        self.assertEqual((today, before.read_bytes()), (judge, b"yesterday"))
        adopted = improvement_loop.agree({"decision": "adopt"}, {"verdict": "gain"}, "a")
        refused = improvement_loop.agree(adopted, {"verdict": "no_gain"}, "b", "judge_before")
        self.assertEqual((refused["decision"], refused["judge"]["verdict"], refused["judge_before"]["verdict"]), ("inconclusive", "gain", "no_gain"))
        self.assertIn("the judge of the last turn", refused["next"])

    def test_the_ring_of_the_real_projects_has_no_loose_end(self):
        world = loop_state.World(Path(__file__).resolve().parents[1])
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        self.assertEqual(ring.problems(world), [])
        self.assertEqual(ring.crates(world).circles(), [("louis-vision", "premium-discount")])


if __name__ == "__main__":
    unittest.main()
