import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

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
        self.assertEqual([item["from"] for item in self.tracks[PAGES]["inbox"]], ["bench.1"], "what was passed on is no longer asked of this axis")

    def test_what_is_passed_on_takes_its_own_trail_along(self):
        """An older request from the same axis was being worked at. The new one left the inbox with the trail of the old one, and the relay that had asked for it
        stood in nobody's trail any more."""
        old, new = {"from": "bench.3", "trail": ["bench.3"]}, {"from": "bench.3", "what": "w", "since": NOW.isoformat(), "check": None, "trail": ["bench.1", "bench.3"]}
        self.tracks[PAGES]["round"]["for"], self.tracks[PAGES]["inbox"] = [old], [new]
        loop_state.hand_over(self.tracks, self.world(), PAGES, FIND, "x", NOW, "bench.3")
        self.assertEqual(([item["trail"] for item in self.tracks[FIND]["inbox"]], self.tracks[PAGES]["inbox"], self.tracks[PAGES]["round"]["for"]), ([["bench.1", "bench.3", PAGES]], [], [old]))
        loop_state.hand_over(self.tracks, self.world(), PAGES, FIND, "y", NOW, "bench.3")
        self.assertEqual((self.tracks[FIND]["inbox"][1]["trail"], self.tracks[PAGES]["round"]["for"]), (["bench.3", PAGES], []))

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
            self.tracks[FIND]["recheck"] = []  # it has looked since
            loop_state.spread(self.tracks, self.world(), JUDGE, later(days=number))
        self.assertIn("the ring turns in place", self.tracks[FIND]["parked"]["why"])

    def test_calls_without_a_look_in_between_are_one_look(self):
        """Three repairs below called a relay that had not been run since. The next one would have stopped it for turning in place."""
        for number in range(1, 2 * ring.AROUND + 2):
            self.tracks[JUDGE]["history"] = [{"round": f"R{number:03d}", "decision": "fix", "loop_id": f"IL-{number}", "stage": "gain", "new_answers": True}]
            loop_state.spread(self.tracks, self.world(), JUDGE, later(days=number))
        self.assertNotIn("parked", self.tracks[FIND])
        self.assertEqual((self.tracks[FIND]["around"], len(self.tracks[FIND]["recheck"])), (["IL-1"], 2 * ring.AROUND + 1), "every cause is kept, one look is asked for")

    def test_an_axis_that_turns_in_place_stays_stopped(self):
        """The next repair below set it free again, and two repairs that undo each other could go on."""
        for number in range(1, ring.AROUND + 3):
            self.tracks[JUDGE]["history"] = [{"round": f"R{number:03d}", "decision": "fix", "loop_id": f"IL-{number}", "stage": "gain", "new_answers": True}]
            loop_state.spread(self.tracks, self.world(), JUDGE, later(days=number))
            self.assertEqual("parked" in self.tracks[FIND], number > ring.AROUND, number)
            if number <= ring.AROUND:
                self.tracks[FIND]["recheck"] = []  # it looked

    def test_two_requests_from_one_place_are_two(self):
        """One was passed on, and the other was in no loop any more."""
        self.tracks[PAGES]["inbox"] = [{"from": "bench.3", "what": what, "since": NOW.isoformat(), "check": None, "trail": ["bench.3"]} for what in ("frames", "lists")]
        world = self.world()
        with self.assertRaisesRegex(loop_state.Blocked, "bench.3 asked for 2 things: frames; lists"):
            loop_state.hand_over(self.tracks, world, PAGES, FIND, "the lists come from below", NOW, "bench.3")
        self.assertEqual((len(self.tracks[PAGES]["inbox"]), self.tracks[FIND]["inbox"]), (2, []), "nothing moves before it is clear which")
        self.tracks[PAGES]["inbox"][0]["check"] = "test_frames"
        loop_state.hand_over(self.tracks, world, PAGES, FIND, "the lists come from below", NOW, "bench.3")
        self.assertEqual([row["what"] for row in self.tracks[PAGES]["inbox"]], ["frames"], "the one with a check of its own stays")
        self.tracks[PAGES]["round"]["for"] = [{"from": "bench.5", "trail": ["bench.5"]}]
        loop_state.hand_over(self.tracks, world, PAGES, FIND, "this one too", NOW, "bench.5")
        self.assertEqual((self.tracks[PAGES]["round"]["for"], self.tracks[FIND]["inbox"][-1]["trail"]), ([], ["bench.5", PAGES]), "also what the scenario had taken in")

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
        before.unlink()  # another machine, or a folder that was cleaned: the programs are not in git
        with self.assertRaisesRegex(ValueError, "judge of that turn is not on this machine. Build it from premium-discount"):
            ring.both_judges(self.base, judge)
        rebuilt = mock.patch.object(ring, "says", lambda file: "the same answers")
        with rebuilt:  # built again it is another file, and says the same
            file = self.base / "harness" / "ring.jsonl"
            file.write_text(json.dumps({**json.loads(file.read_text(encoding="utf-8")), "judge_says": "the same answers"}) + "\n", encoding="utf-8")
            before.write_bytes(b"yesterday, built again")
            self.assertEqual(ring.both_judges(self.base, judge), [judge, before])
        adopted = improvement_loop.agree({"decision": "adopt"}, {"verdict": "gain"}, "a")
        refused = improvement_loop.agree(adopted, {"verdict": "no_gain"}, "b", "judge_before")
        self.assertEqual((refused["decision"], refused["judge"]["verdict"], refused["judge_before"]["verdict"]), ("inconclusive", "gain", "no_gain"))
        self.assertIn("the judge of the last turn", refused["next"])

    CHANGED = "pub fn gain(x: f64) -> bool {\n    x > 0.1\n}\n\npub fn slices(x: f64) -> bool {\n    gain(x)\n}\n"

    def test_only_a_version_that_others_can_fetch_is_asked_for(self):
        """The first line of `next` asked for a day to name a commit that had never been pushed, and hid two versions that could have been named."""
        self.pinned()
        repo = self.repos["premium-discount"]
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.merge("crates/pd-judge/src/lib.rs", self.CHANGED)
        rows = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertNotIn("ring", [row["kind"] for row in rows])
        self.assertTrue(any("only this machine has the newer one" in row["do"] for row in rows if row["kind"] == "user"), "it is said, and stands before nothing that can be done")
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        head = git(repo, "rev-parse", "HEAD").strip()
        first = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)[0]
        self.assertEqual((first["kind"], first["axis"], f"raise its pins to {head[:8]}" in first["do"]), ("ring", "louis-vision", True))
        git(repo, "update-ref", "refs/remotes/upstream/main", "HEAD~1")
        self.assertEqual(ring.merged(repo), git(repo, "rev-parse", "HEAD~1").strip(), "the manifests name the project itself, not a fork of it")

    def test_the_lowest_pin_is_raised_first(self):
        """Raised from the top, the upper one names a version that still names the old one below it, and has to be raised again."""
        self.close_the_circle()
        self.pinned()
        eye = self.repos["louis-vision"]
        with (self.repos["premium-discount"] / "apps/desktop/Cargo.toml").open("a", encoding="utf-8") as file:
            file.write(f'lv-pin = {{ git = "https://github.com/Qntology/louis-vision", rev = "{git(eye, "rev-parse", "HEAD").strip()}" }}\n')
        self.merge("crates/pd-judge/src/lib.rs", self.CHANGED)
        with (eye / "crates/lv-see/src/lib.rs").open("a", encoding="utf-8") as file:
            file.write("\npub fn more() {}\n")
        git(eye, "commit", "-qam", "sees more")
        self.assertEqual([row[0] for row in ring.behind(self.world())], ["premium-discount", "louis-vision"])
        rows = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual([row["axis"] for row in rows if row["kind"] == "ring"], ["louis-vision", "premium-discount"])

    def test_one_build_holds_one_version_of_a_library(self):
        """logis-center hands a head of premium-discount to louis-vision. With two versions in one build these are two types, so it can only follow louis-vision."""
        self.pinned()
        heads = {project: git(self.repos[project], "rev-parse", "HEAD").strip() for project in ("premium-discount", "louis-vision")}
        with (self.repos["logis-center"] / "apps/desktop/Cargo.toml").open("a", encoding="utf-8") as file:
            for project, head in heads.items():
                file.write(f'{project} = {{ git = "https://github.com/Qntology/{project}", rev = "{head}" }}\n')
        git(self.repos["logis-center"], "commit", "-qam", "pins")
        self.merge("crates/pd-judge/src/lib.rs", self.CHANGED)
        rows = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual([row["axis"] for row in rows if row["kind"] == "ring"], ["louis-vision"])
        self.assertTrue(any(row["axis"] == "logis-center" and "It can follow when a version of louis-vision" in row["do"] for row in rows if row["kind"] == "waits"))

    def test_a_repair_that_is_called_from_above_is_carried_up_first(self):
        """A pin can be behind and nothing be lost by it. The one that holds back a repair which somebody above calls stands before every round."""
        self.pinned()
        self.merge("crates/pd-judge/src/lib.rs", self.CHANGED)
        self.tracks[PAGES]["step"] = "change"
        rows = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual((rows[0]["axis"], [row["kind"] for row in rows[:2]], "It calls none of the improvements" in rows[1]["do"]), (PAGES, ["step", "ring"], True))
        file = self.base / "ledger" / "improvement_loops.jsonl"
        file.parent.mkdir(exist_ok=True)
        row = {"loop_id": "IL-9", "decision": "fix", "created_at": datetime.now(timezone.utc).isoformat(), "round": {"card": f"rounds/{JUDGE}-R001.json", "stage": "gain", "files": ["crates/pd-judge/src/lib.rs"]}}
        file.write_text(json.dumps(row) + "\n", encoding="utf-8")
        first = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)[0]
        self.assertEqual((first["kind"], first["axis"], "among it IL-9, which it calls" in first["do"]), ("ring", "louis-vision", True))
        found = ring.state(self.world(), self.tracks)
        self.assertTrue(found["unseen"][0].startswith("IL-9: louis-vision calls it"), "the ring does not rest before it has arrived")

    def test_an_axis_that_only_rose_does_not_turn_in_place(self):
        """Every repair below it had made it better or left it as it was, and the next call would have stopped it: two repairs undo each other."""
        file = self.base / "ledger" / "nn_test_runs.jsonl"
        file.parent.mkdir(exist_ok=True)

        def runs(*right):
            rows = [{"family": FIND, "recorded_at": later(days=day).isoformat(), "stages": {"look": [passed, 10]}} for day, passed in enumerate(right)]
            file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

        def call(number):
            self.tracks[JUDGE]["history"] = [{"round": f"R{number:03d}", "decision": "fix", "loop_id": f"IL-{number}", "stage": "gain", "new_answers": True}]
            self.tracks[FIND]["recheck"] = []  # it has looked since
            loop_state.spread(self.tracks, self.world(), JUDGE, later(days=number))
        runs(5, 6, 7)
        for number in range(1, 2 * ring.AROUND + 2):
            call(number)
        self.assertNotIn("parked", self.tracks[FIND])
        runs(5, 7, 6)
        call(9)
        self.assertIn("the ring turns in place", self.tracks[FIND]["parked"]["why"])

    def test_the_ring_of_the_real_projects_has_no_loose_end(self):
        world = loop_state.World(Path(__file__).resolve().parents[1])
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        self.assertEqual(ring.problems(world), [])
        self.assertEqual(ring.crates(world).circles(), [("louis-vision", "premium-discount")])


if __name__ == "__main__":
    unittest.main()
