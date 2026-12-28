import json
import os
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, LoopWorld, git, later  # noqa: E402

from benchloop import loop_state as loop  # noqa: E402

PAGES, FIND, JUDGE = "logis-center.pages", "louis-vision.find", "premium-discount.judge"
FILE = "crates/lc-read/src/lib.rs"


class LoopState(LoopWorld):
    def look(self, key=PAGES, name="nn.log", now=NOW, **stages):
        """Run the scenario of the axis and enter what it said."""
        self.write_card(key, nn=self.log(name, **stages))
        return self.advance(key, now)

    def decided(self, decision, key=PAGES):
        """A round whose card was decided; the change is still lying in the project."""
        track = self.tracks[key]
        self.write_card(key, claim="gain", change={"stage": "split", "layer": "rule", "files": [FILE], "base_commit": git(self.repos["logis-center"], "rev-parse", "HEAD").strip()})
        row = {"loop_id": "IL-036", "decision": decision, "round": {"card": track["round"]["card"], "stage": "split"}}
        (self.base / "ledger").mkdir(exist_ok=True)
        (self.base / "ledger/improvement_loops.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        (self.repos["logis-center"] / FILE).write_text("pub fn read() {}\n\npub fn split() {\n    better();\n}\n", encoding="utf-8")
        track["step"] = "close"
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=["IL-036: learned"]))

    def test_the_state_survives_a_restart(self):
        self.tracks[PAGES]["step"] = "compare"
        loop.save(self.base / "loops", PAGES, self.tracks[PAGES])
        self.assertEqual(loop.load(self.base / "loops")[PAGES]["step"], "compare")
        self.assertEqual([f.name for f in (self.base / "loops").iterdir()], [f"{PAGES}.json"])

    def test_no_step_is_left_without_its_result(self):
        self.stops("write the card", self.advance, PAGES)
        self.write_card(PAGES)
        for step in loop.STEPS:
            self.tracks[PAGES].update(step=step, seen={"level": 1, "stages": {}, "log": "x"})
            with self.assertRaises(loop.Blocked):
                self.advance(PAGES)
            self.assertEqual(self.tracks[PAGES]["step"], step)

    def test_a_broken_stage_is_worked_on(self):
        self.assertEqual(self.look(read=(5, 5), split=(1, 2)), "plan")
        self.assertEqual(self.tracks[PAGES]["broken"], ["split", "1 of 2 checks fail"])

    def test_a_stage_that_no_app_reaches_is_broken_although_its_tests_pass(self):
        self.look(JUDGE, gain=(3, 3), slices=(3, 3))
        self.assertEqual((self.tracks[JUDGE]["step"], self.tracks[JUDGE]["broken"]), ("plan", ["slices", "no app gets there"]))

    def test_a_scenario_that_finds_nothing_is_sharpened(self):
        self.assertEqual(self.look(read=(5, 5), split=(2, 2)), "sharpen")
        self.write_card(PAGES, sharpened={"why": "tables inside tables", "files": [FILE]})
        self.stops("still the run from before", self.advance, PAGES)
        self.write_card(PAGES, nn=self.log("nn2.log", read=(5, 5), split=(2, 2)))
        self.stops("no stage became visible and no check was added", self.advance, PAGES)
        self.write_card(PAGES, nn=self.log("nn2.log", read=(9, 9), split=(1, 1)))
        self.stops("split has fewer checks", self.advance, PAGES)
        self.assertEqual(self.look(name="nn2.log", read=(5, 5), split=(3, 4)), "plan")
        self.assertEqual((self.tracks[PAGES]["seen"]["level"], self.tracks[PAGES]["broken"]), (2, ["split", "1 of 4 checks fail"]))

    def test_a_blind_stage_comes_before_the_failure_behind_it(self):
        nn = self.log("nn.log", split=(1, 2))
        nn["stages"]["read"] = {"not_measured": "no truth for it yet"}
        self.write_card(PAGES, nn=nn)
        self.assertEqual(self.advance(PAGES), "sharpen")
        self.assertEqual(self.tracks[PAGES]["broken"], ["read", "nobody can see whether it works"])
        # When it cannot be made visible, the failure that can be seen is worked on.
        self.assertEqual([loop.fail(self.tracks[PAGES], self.world(), "no truth", NOW) for _ in range(loop.TRIES)], ["sharpen", "plan"])
        self.assertEqual(self.tracks[PAGES]["broken"], ["split", "1 of 2 checks fail"])

    def test_a_project_that_passes_everything_hands_the_turn_on(self):
        self.look(read=(5, 5), split=(2, 2))
        for n in range(loop.TRIES):
            self.write_card(PAGES, sharpened={"why": "w", "files": [FILE]})
            self.look(name=f"nn{n}.log", read=(6 + n, 6 + n), split=(2, 2), now=later(hours=n))
        track = self.tracks[PAGES]
        self.assertEqual((track["step"], track["round"]["id"], track["history"][-1]["decision"], track["seen"]["level"]), ("scenario", "R002", "held", 3))
        self.assertNotIn("parked", track)

    def test_every_project_gets_its_turn(self):
        order = []
        for n in range(6):
            row = loop.next_actions(self.world(), self.tracks, [], now=later(days=n))[0]
            order.append(row["axis"])
            loop._end(self.tracks[row["axis"]], {"decision": "held", "why": "x"}, "rule", later(days=n))
        self.assertEqual(order, [JUDGE, FIND, PAGES] * 2)

    def test_an_open_round_is_finished_first(self):
        self.tracks[PAGES]["step"] = "change"
        self.assertEqual([row["axis"] for row in loop.next_actions(self.world(), self.tracks, [], now=NOW)], [PAGES, JUDGE, FIND])

    def test_the_harness_comes_before_every_project(self):
        self.assertEqual(loop.next_actions(self.world(), self.tracks, ["M-01 has no test"], now=NOW)[0]["kind"], "harness")

    def test_a_change_below_makes_the_axes_above_look_again(self):
        self.look(read=(5, 5), split=(2, 2))
        self.tracks[FIND]["history"].append({"decision": "fix", "loop_id": "IL-040"})
        self.assertEqual(loop.spread(self.tracks, self.world(), FIND, later(days=1)), [PAGES])
        self.tracks[PAGES]["step"] = "scenario"
        rows = loop.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual(rows[0]["axis"], PAGES)
        self.assertIn("IL-040", rows[0]["do"])
        os.utime(self.base / "nn.log", (NOW.timestamp(),) * 2)
        self.stops("run the scenario again", self.advance, PAGES)
        os.utime(self.base / "nn.log", (later(days=2).timestamp(),) * 2)
        self.advance(PAGES)
        self.assertEqual(self.tracks[PAGES]["recheck"], [])

    def test_nothing_is_planned_on_a_run_from_before_a_change_below(self):
        self.look(read=(5, 5), split=(1, 2))
        self.assertEqual(self.tracks[PAGES]["step"], "plan")
        os.utime(self.base / "nn.log", (NOW.timestamp(),) * 2)
        self.tracks[PAGES]["recheck"] = [{"because": "IL-040 in " + FIND, "since": later(days=1).isoformat()}]
        self.assertIn("loop.py again", "\n".join(loop.missing(self.tracks[PAGES], self.world())))
        os.utime(self.base / "nn.log", (later(days=2).timestamp(),) * 2)
        self.assertNotIn("loop.py again", "\n".join(loop.missing(self.tracks[PAGES], self.world())))

    def test_a_failure_from_below_is_handed_down_and_becomes_a_check(self):
        with self.assertRaisesRegex(loop.Blocked, "is not connected with"):
            loop.hand_over(self.tracks, self.world(), PAGES, JUDGE, "x")
        self.tracks[FIND]["parked"] = {"waits_for": "new-approach", "why": "x"}
        loop.hand_over(self.tracks, self.world(), PAGES, FIND, "buttons without text are missed", NOW)
        self.assertNotIn("parked", self.tracks[FIND])
        self.write_card(FIND, nn=self.log("nn.log", look=(5, 5), find=(2, 2)))
        self.stops("Add a check for it", self.advance, FIND)
        self.tracks[FIND]["inbox"][0]["check"] = "icons:"
        self.stops("the log has no icons:", self.advance, FIND)
        self.tracks[FIND]["inbox"][0]["check"] = "find: 2 of 2"
        self.advance(FIND)
        self.assertEqual(self.tracks[FIND]["inbox"], [])

    def test_an_ability_no_app_uses_asks_the_axis_above(self):
        self.look(JUDGE, gain=(3, 3), slices=(3, 3))
        loop.hand_over(self.tracks, self.world(), JUDGE, FIND, "use slices", NOW)
        self.assertEqual(self.tracks[FIND]["inbox"][0]["from"], JUDGE)
        # Now the axis above uses it: judged anew, nothing is broken here any more.
        see = self.repos["louis-vision"] / "crates/lv-see/src/lib.rs"
        see.write_text(see.read_text(encoding="utf-8").replace("pd_judge::gain(1.0)", "pd_judge::slices(1.0)"), encoding="utf-8")
        loop.look_again(self.tracks[JUDGE], self.world())
        self.assertEqual(self.advance(JUDGE), "sharpen")
        self.tracks[JUDGE]["step"] = "compare"
        with self.assertRaisesRegex(loop.Blocked, "only before the change"):
            loop.look_again(self.tracks[JUDGE], self.world())

    def test_a_plan_starts_at_the_first_broken_stage(self):
        self.look(read=(4, 5), split=(1, 2))
        change = {"stage": "split", "layer": "rule", "files": [FILE], "base_commit": "HEAD"}
        self.write_card(PAGES, claim="fix", change=change)
        self.stops("read breaks first", self.advance, PAGES)
        self.write_card(PAGES, change={**change, "stage": "read"})
        self.assertEqual(self.advance(PAGES), "change")

    def test_a_fix_has_to_fix_something(self):
        self.look(read=(5, 5), split=(1, 2))
        self.write_card(PAGES, claim="fix", dev={"unaffected": "not in the program"},
                        change={"stage": "split", "layer": "rule", "files": [FILE], "base_commit": "HEAD", "tests": ["keeps"], "fires": ["keeps"]})
        self.assertEqual(self.advance(PAGES), "change")
        self.stops("is the same as in HEAD", self.advance, PAGES)
        (self.repos["logis-center"] / FILE).write_text("pub fn read() {}\n\npub fn split() {\n    keeps();\n}\n\nfn keeps() {}\n", encoding="utf-8")
        self.assertEqual(self.advance(PAGES), "compare")
        self.write_card(PAGES, nn_after=self.log("after.log", read=(5, 5), split=(1, 2)))
        self.stops("nothing was fixed", self.advance, PAGES)
        self.write_card(PAGES, nn_after=self.log("after.log", read=(5, 5), split=(2, 2)))
        self.assertEqual(self.advance(PAGES), "decide")
        row = {"loop_id": "IL-037", "decision": "fix", "round": {"card": self.tracks[PAGES]["round"]["card"], "stage": "split"}}
        (self.base / "ledger").mkdir(exist_ok=True)
        (self.base / "ledger/improvement_loops.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=["IL-037: learned"]))
        self.assertEqual([self.advance(PAGES), self.advance(PAGES)], ["close", "scenario"])
        self.assertEqual((self.tracks[PAGES]["seen"]["stages"]["split"], self.tracks[PAGES]["seen"]["log"]), ([2, 2], "after.log"), "the axis is as good as after the repair")

    def test_a_stage_no_app_got_to_is_repaired_by_a_way_to_it(self):
        lib, app = "crates/lc-read/src/lib.rs", "apps/desktop/src/lib.rs"
        flow = [{"stage": "read", "code": f"{lib}::fn read", "does": "d"}, {"stage": "body", "code": "crates/lc-read/src/lonely.rs::fn body", "does": "d"}]
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(flow=flow, paths=["crates/lc-read/", "apps/desktop/"]))

        def connect(text):
            (self.repos["logis-center"] / app).write_text(text, encoding="utf-8")

        connected = "pub fn run() {\n    lc_read::read();\n    lc_read::lonely::body();\n    lv_see::find();\n}\n\nfn keeps() {}\n"
        connect(connected)  # the way was made before the scenario was entered: only the commit still knows that there was none
        blind = self.log("before.log", read=(4, 5))
        blind["stages"]["body"] = {"not_measured": "no app asks for it"}
        self.tracks[PAGES]["step"] = "scenario"
        self.write_card(PAGES, claim="fix", dev={"unaffected": "not in the program"}, nn=blind,
                        change={"stage": "body", "layer": "rule", "files": [app], "base_commit": "HEAD", "tests": ["keeps"], "silent": "only the way was made", "why_not_first_broken": "nobody can use it"})
        while self.tracks[PAGES]["step"] != "compare":
            self.advance(PAGES)
        self.write_card(PAGES, nn_after=self.log("after.log", read=(4, 5), body=(9, 10)))
        self.assertEqual(self.advance(PAGES), "decide")
        # Measured before, it was within reach: then nine of ten again repairs nothing.
        self.tracks[PAGES]["step"] = "compare"
        self.write_card(PAGES, nn=self.log("before.log", read=(4, 5), body=(9, 10)))
        self.stops("nothing was fixed", self.advance, PAGES)

    def test_what_was_learned_has_to_be_written_down_and_a_commit_is_the_users(self):
        self.decided("adopt")
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=[]))
        self.stops("write what IL-036 taught", self.advance, PAGES)
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=["IL-036: x"]))
        self.assertEqual(self.advance(PAGES), "scenario")
        track, world = self.tracks[PAGES], self.world()
        self.assertEqual([(row["loop_id"], row["files"]) for row in track["uncommitted"]], [("IL-036", [FILE])])
        self.assertEqual(loop.uncommitted(world, self.tracks), [(PAGES, "IL-036", [FILE])])
        loop.spread(self.tracks, world, PAGES, NOW)
        self.assertTrue(world.benchmarks["wmb"]["official_due"])
        self.assertIn("official", [row["kind"] for row in loop.next_actions(world, self.tracks, [], now=NOW)])
        # A repair that the benchmark's program does not contain leaves its score as it is.
        world = self.world()
        self.tracks[PAGES]["history"][-1]["new_answers"] = False
        loop.spread(self.tracks, world, PAGES, NOW)
        self.assertNotIn("official_due", world.benchmarks["wmb"])

    def test_what_was_merged_is_no_longer_reported_as_waiting_for_a_commit(self):
        self.decided("adopt")
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(learned=["IL-036: x"]))
        self.advance(PAGES)
        git(self.repos["logis-center"], "add", ".")
        git(self.repos["logis-center"], "commit", "-qm", "merged")
        (self.repos["logis-center"] / FILE).write_text("pub fn read() {}\n\npub fn split() {\n    the_next_round();\n}\n", encoding="utf-8")
        self.assertEqual(loop.uncommitted(self.world(), self.tracks), [], "the file was changed again, for another round")
        self.assertEqual(self.tracks[PAGES]["uncommitted"], [])

    def test_a_rejected_change_has_to_be_taken_back_and_the_next_layer_follows(self):
        self.decided("reject")
        self.stops("still changed", self.advance, PAGES)
        git(self.repos["logis-center"], "checkout", "-q", "--", FILE)
        self.assertEqual(self.advance(PAGES), "scenario")
        self.assertEqual((self.tracks[PAGES]["round"]["id"], self.tracks[PAGES]["round"]["layer"]), ("R002", "sds"))

    def test_a_layer_that_has_done_what_it_can_is_left_with_a_number(self):
        why = "the look of a value settles 47 of 360"
        self.stops("a layer is left at the step plan", loop.climb, self.tracks[PAGES], self.world(), why)
        self.look(read=(5, 5), split=(1, 2))
        self.stops("did not help split", loop.climb, self.tracks[PAGES], self.world(), why)
        self.decided("fix")
        self.assertEqual(self.advance(PAGES), "scenario")
        self.look(name="again.log", read=(5, 5), split=(1, 2))
        self.stops("say with a number", loop.climb, self.tracks[PAGES], self.world(), "it is not enough")
        self.assertEqual(loop.climb(self.tracks[PAGES], self.world(), why), "sds")
        track = self.tracks[PAGES]
        self.assertEqual((track["step"], track["round"]["id"], track["round"]["layer"], track["history"][-1]["decision"]), ("plan", "R002", "sds", "the layer is at its end"))
        self.stops("did not help split", loop.climb, track, self.world(), why)

    def test_a_card_at_a_later_stage_climbs_when_the_layer_has_just_helped_the_axis(self):
        why = "the rule brings 5 of 5, what is left loses against its neighbours"
        self.look(read=(5, 5), split=(1, 2))
        self.decided("fix")
        self.advance(PAGES)
        self.look(name="again.log", read=(4, 5), split=(1, 2))
        self.stops("did not help read", loop.climb, self.tracks[PAGES], self.world(), why)
        self.write_card(PAGES, change={"stage": "split", "layer": "sds"})
        self.stops("did not help read", loop.climb, self.tracks[PAGES], self.world(), why)
        self.write_card(PAGES, change={"stage": "split", "layer": "sds", "why_not_first_broken": "read waits for a file that is not on this machine"})
        self.assertEqual(loop.climb(self.tracks[PAGES], self.world(), why), "sds")
        self.assertEqual(self.tracks[PAGES]["history"][-1]["stage"], "split")

    def test_the_name_of_the_benchmark_is_checked_before_a_card_is_frozen(self):
        self.look(read=(5, 5), split=(1, 2))
        for name, stops in (("wmb", False), (f"nn:{PAGES}", False), ("wmb-of-old", True)):
            self.write_card(PAGES, claim="gain", benchmark=name, data="wmb", why_this_benchmark="x", change={"stage": "split", "layer": "rule"})
            self.assertEqual(any("is unknown; this axis is decided on" in problem for problem in loop.missing(self.tracks[PAGES], self.world())), stops, name)

    def test_failing_leads_through_the_layers_and_then_to_another_idea(self):
        track, seen = self.tracks[PAGES], []
        while not track.get("parked"):
            seen.append(track["round"]["layer"])
            track["step"] = "compare"
            loop.fail(track, self.world(), "no gain", NOW)
        self.assertEqual(seen, [layer for layer in ("rule", "sds", "distill") for _ in range(loop.TRIES)])  # local-model is null here
        rows = loop.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual([(r["axis"], r["kind"]) for r in rows], [(JUDGE, "step"), (FIND, "step"), (PAGES, "parked")])

    def test_a_failure_at_another_stage_begins_with_the_cheapest_layer(self):
        """Two rules did not help the ranking. Then no month was read any more, and that was to be repaired with statistics because the rules were used up."""
        for broken, layer in ((dict(read=(5, 5), split=(1, 2)), "sds"), (dict(read=(3, 5), split=(1, 2)), "rule")):
            self.setUp()
            self.look(read=(5, 5), split=(1, 2))
            for number in range(loop.TRIES):
                loop.fail(self.tracks[PAGES], self.world(), f"no gain {number}", NOW)
            self.assertEqual([row["stage"] for row in self.tracks[PAGES]["history"]], ["split"] * loop.TRIES)
            self.look(name="again.log", **broken)
            self.assertEqual((self.tracks[PAGES]["step"], self.tracks[PAGES]["round"]["layer"]), ("plan", layer), broken)

    def test_a_failure_left_for_later_does_not_put_the_layers_back(self):
        """A card works at a later stage and says why. The stage that breaks first is always another one then, and the axis began with rules for ever."""
        layers = []
        for number in range(3):
            self.look(name=f"run{number}.log", read=(9, 10), split=(1, 2))
            layers.append(self.tracks[PAGES]["round"]["layer"])
            for again in range(loop.TRIES):
                self.write_card(PAGES, change={"stage": "split", "layer": layers[-1], "why_not_first_broken": "read waits for a file that is not on this machine"})
                loop.fail(self.tracks[PAGES], self.world(), f"no gain {again}", NOW)
        self.assertEqual(layers, ["rule", "sds", "distill"])
        self.assertEqual({(row["stage"], row["broken"]) for row in self.tracks[PAGES]["history"]}, {("split", "read")})
        self.assertIn("every layer was tried", self.tracks[PAGES]["parked"]["why"])

    def test_the_layer_follows_the_stage_the_card_works_at(self):
        """What was left for later was repaired at last, with a rule, and the loop asked for statistics because rules were used up at the other stage."""
        later_on = {"stage": "split", "layer": "rule", "why_not_first_broken": "read waits for a file that is not on this machine"}
        self.look(read=(9, 10), split=(1, 2))
        for again in range(loop.TRIES):
            self.write_card(PAGES, change=later_on)
            loop.fail(self.tracks[PAGES], self.world(), f"no gain {again}", NOW)
        self.look(name="again.log", read=(9, 10), split=(1, 2))
        self.assertEqual(self.tracks[PAGES]["round"]["layer"], "sds")
        for change, said in (({"stage": "read", "layer": "rule"}, []), ({"stage": "read", "layer": "sds"}, ["the card changes the layer sds, but rule is next"]),
                             ({**later_on, "layer": "sds"}, []), (later_on, ["the card changes the layer rule, but sds is next"])):
            self.write_card(PAGES, change=change)
            self.assertEqual([problem for problem in loop.missing(self.tracks[PAGES], self.world()) if "is next" in problem], said, change)

    def test_what_failed_is_written_down_with_the_layer_of_the_card(self):
        """An idea for the stage that had been left for later was dropped before the plan was left. The history said that statistics had been tried there, and
        the second rule was refused."""
        self.look(read=(9, 10), split=(1, 2))
        for again in range(loop.TRIES):
            self.write_card(PAGES, change={"stage": "split", "layer": "rule", "why_not_first_broken": "read waits for a file"})
            loop.fail(self.tracks[PAGES], self.world(), f"no gain {again}", NOW)
        self.look(name="again.log", read=(9, 10), split=(1, 2))
        self.write_card(PAGES, change={"stage": "read", "layer": "rule"})
        loop.fail(self.tracks[PAGES], self.world(), "the first rule for read helped nobody", NOW)
        track = self.tracks[PAGES]
        self.assertEqual((track["history"][-1]["stage"], track["history"][-1]["layer"], track["round"]["layer"], track["round"]["tries"]), ("read", "rule", "rule", 1))
        self.write_card(PAGES, change={"stage": "read", "layer": "rule"})
        self.assertEqual([problem for problem in loop.missing(track, self.world()) if "is next" in problem], [], "a second rule may be tried")
        for stage, layer, said in (("split", "sds", []), ("split", "rule", ["the card changes the layer rule, but sds is next"]), ("read", "sds", ["the card changes the layer sds, but rule is next"])):
            self.write_card(PAGES, change={"stage": stage, "layer": layer, "why_not_first_broken": "w"})
            self.assertEqual([problem for problem in loop.missing(track, self.world()) if "is next" in problem], said, "what is used up at one stage is so there, whatever was tried elsewhere since")
        self.write_card(PAGES, change={"stage": "read", "layer": "rule"})
        loop.fail(track, self.world(), "the second one neither", NOW)
        self.write_card(PAGES, change={"stage": "read", "layer": "sds"})
        track["step"] = "plan"
        self.assertEqual([problem for problem in loop.missing(track, self.world()) if "is next" in problem], [])

    def test_nobody_waits_for_an_axis_that_passes_everything(self):
        """A relay had handed a failure down, it was repaired further below, and `next` still said that the relay waits for the axis in between."""
        self.tracks[PAGES]["round"]["for"] = [{"from": "bench.3", "trail": ["bench.3"]}]
        self.look(read=(5, 5), split=(2, 2))
        for number in range(loop.TRIES):
            self.write_card(PAGES, sharpened={"why": "w", "files": [FILE]})
            self.look(name=f"all{number}.log", read=(6 + number, 6 + number), split=(2, 2))
        self.assertEqual(self.tracks[PAGES]["history"][-1]["decision"], "held")
        self.assertNotIn("for", self.tracks[PAGES]["round"])

    def test_failures_of_another_axis_are_not_dropped(self):
        """The run of one axis counted 453 failures at a stage of another one, which went on saying that everything passes."""
        run = self.log("nn.log", read=(5, 5), split=(1, 2))
        with (self.base / "nn.log").open("a", encoding="utf-8") as log:
            log.write("STAGE frames: 1 of 5 boxes\nSTAGE kinds: 3 of 3 pages\n")
        self.write_card(PAGES, nn=run)
        self.stops("4 of 5 checks wrong at frames, and that is no stage of this axis", self.advance, PAGES)
        self.write_card(PAGES, nn={**run, "elsewhere": {"frames": "handed to logis-center.fields"}})
        self.assertEqual(self.advance(PAGES), "plan")

    def test_what_was_left_broken_comes_back_in_the_next_round(self):
        """A card left nine cells to the next round. That one did not know them, and its first run took them as the way things are."""
        self.decided("fix")
        after = self.log("after.log", read=(4, 5), split=(2, 2))
        os.utime(self.base / "after.log", (NOW.timestamp(),) * 2)
        self.write_card(PAGES, nn=self.log("before.log", read=(5, 5), split=(1, 2)), nn_after={**after, "newly_broken": {"read": "the wide tables"}})
        self.tracks[PAGES]["recheck"] = [{"because": because, "since": since.isoformat()} for because, since in (("IL-030", later(days=-9)), ("IL-035", later(days=9)))]
        self.assertEqual(self.advance(PAGES), "scenario")
        track = self.tracks[PAGES]
        self.assertEqual([call["because"] for call in track["recheck"]], ["IL-035"], "the run after the change was a look at what came before it")
        self.assertEqual((track["inbox"][0]["from"], track["inbox"][0]["what"].startswith("read: IL-036 broke what had been right")), (PAGES, True))
        self.assertIn("the wide tables", next(row for row in loop.next_actions(self.world(), self.tracks, [], now=NOW) if row["axis"] == PAGES)["do"])

    def test_a_neighbour_whose_files_were_changed_looks_again(self):
        """Five repairs in the files of one axis were made by the axes beside it, and nobody asked it whether its old numbers still held."""
        twin = "logis-center.twin"
        self.edit_profile("logis-center", lambda profile: profile["axes"].update(twin={**profile["axes"]["pages"], "relies_on": [], "benchmarks": []}))
        self.tracks[twin] = loop.new_track(twin, "rule")
        self.decided("fix")
        row = {"loop_id": "IL-036", "decision": "fix", "round": {"card": self.tracks[PAGES]["round"]["card"], "stage": "split", "files": [FILE]}}
        (self.base / "ledger/improvement_loops.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.assertEqual(self.advance(PAGES), "scenario")
        self.assertEqual(loop.spread(self.tracks, self.world(), PAGES, NOW), [twin])
        self.assertEqual(self.tracks[twin]["recheck"][0]["because"], "IL-036 in " + PAGES)

    def test_what_waits_behind_an_open_round_is_said(self):
        """An open round nobody had asked for stood before two requests of the benchmarks, and nobody could see that they waited."""
        twin = "logis-center.twin"
        self.edit_profile("logis-center", lambda profile: profile["axes"].update(twin={**profile["axes"]["pages"], "relies_on": [], "benchmarks": []}))
        self.tracks[twin] = loop.new_track(twin, "rule")
        self.tracks[PAGES]["step"] = "change"
        self.tracks[twin]["inbox"] = [{"from": "bench.3", "what": "w", "since": NOW.isoformat(), "check": None, "trail": ["bench.3"]}]
        self.assertIn(f"Behind this round waits {twin}, asked by bench.3", loop.next_actions(self.world(), self.tracks, [], now=NOW)[0]["do"])

    def test_there_is_always_something_to_do(self):
        for waits_for in ("user", "new-approach"):
            for track in self.tracks.values():
                track["parked"] = {"waits_for": waits_for, "why": "download", "since": "2027-01-01"}
            self.assertEqual(loop.next_actions(self.world(), self.tracks, [], now=NOW)[0]["kind"], "choose")

    def test_a_job_that_fell_silent_is_started_again(self):
        log = self.base / "job.log"
        log.write_text("page 1", encoding="utf-8")
        self.tracks[PAGES]["job"] = {"what": "scoring", "log": str(log), "done_text": "DONE", "restart": "bash run.sh", "silent_minutes": 30, "started": NOW.isoformat()}

        def first(minutes):
            os.utime(log, (NOW.timestamp() - minutes * 60,) * 2)
            return loop.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual([row["kind"] for row in first(5)], ["step", "step", "running"])
        self.assertEqual(first(45)[0]["kind"], "restart")
        self.assertIn("bash run.sh", first(45)[0]["do"])
        log.write_text("DONE", encoding="utf-8")
        self.assertIn("the job is done", first(45)[0]["do"])

    def test_first_place_is_only_claimed_for_a_full_and_fresh_comparison(self):
        first = {"score": 0.9098, "cases": 7809, "checked": "2026-12-24"}

        def say(today=date(2026, 12, 25), due=False, **mine):
            return loop.official_state({"official": first, "official_score": mine or None, "official_due": due}, today)
        self.assertIn("score all 7809", say())
        self.assertIn("score all 7809", say(score=0.95, cases=7809, due=True))
        self.assertIn("no official score", say(score=0.95, cases=1000))
        self.assertIn("look up the first place", say(date(2026, 12, 25) + timedelta(days=9), score=0.95, cases=7809))
        self.assertIn("below", say(score=0.9053, cases=7809))
        self.assertIn("ask the user", say(score=0.91, cases=7809))

    def test_a_game_server_has_two_tracks_and_a_score_of_our_own_world_is_never_one_of_them(self):
        board = {"checked": "2026-12-28", "cases": 10, "env_version": "0.1.0.dev0", "release": "v0.1", "metric_version": 225}
        first = {"tracks": {"synchronous": {**board, "score": 4.30}, "asynchronous": {**board, "score": 2.40}}}

        def say(today=date(2026, 12, 28), **mine):
            return loop.official_state({"official": first, "official_score": mine, "official_due": True}, today)
        good = {"track": "asynchronous", "env_version": "0.1.0.dev0", "release": "v0.1", "metric_version": 225, "score": 2.5, "cases": 10, "sessions": [f"s-{n}" for n in range(10)]}
        self.assertEqual(say().count("not played"), 2)
        self.assertIn("2.5 against the first place 2.4", say(asynchronous=good))
        self.assertIn("another track", say(synchronous=good))
        self.assertIn("another env_version", say(asynchronous={**good, "env_version": "0.2"}))
        self.assertIn("no official score", say(asynchronous={**good, "sessions": good["sessions"][:9] + ["s-0"]}), "nine games, one of them twice")
        self.assertIn("another track", say(asynchronous={"score": 4.1, "cases": 24}), "matches of our own island")
        self.assertIn("look up", say(date(2027, 1, 20), asynchronous=good))


if __name__ == "__main__":
    unittest.main()
