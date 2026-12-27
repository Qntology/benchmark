import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, LoopWorld, git, later  # noqa: E402

from benchloop import harness, loop_state, relay, scenario_run  # noqa: E402

LEGS = [("louis-vision.find", "look", "앱"), ("logis-center.pages", "read", "앱"), ("logis-center.pages", "split", "앱"), ("premium-discount.judge", "slices", "후보")]
JOINED = "benchmark.joined"


class RelayTests(LoopWorld):
    def setUp(self):
        super().setUp()
        self.bench()
        self.write_documents()
        self.tracks[JOINED] = loop_state.new_track(JOINED, "rule")

    def bench(self, legs=LEGS, **more):
        rows = [row if isinstance(row, dict) else dict(zip(("axis", "stage", "state"), row), truth="t") for row in legs]
        loop_state.save(self.base / "benchmarks", "joined", {"axis": "logis-center.pages", "legs": rows, **more})

    def write_documents(self, change=lambda rows: rows):
        rows = [(n, axis, stage, state) for n, (axis, stage, state) in enumerate(LEGS, 1)]
        table = [f"| `joined.{n}` | {axis} · {stage} | how | {state}. more |" for n, axis, stage, state in change(rows)]
        (self.base / "HARNESS.md").write_text("\n".join(["| 마디 | 갈래 | 참값 | 지금 |", "|---|---|---|---|", *table]) + "\n", encoding="utf-8")
        for project, repo in self.repos.items():
            mine = [f"| `joined.{n}` | {axis.partition('.')[2]} · {stage} | world |" for n, axis, stage, _ in rows if axis.startswith(project)]
            (repo / "HARNESS.md").write_text("\n".join(mine) + "\n", encoding="utf-8")

    def pin(self):
        """logis-center names the versions of the two others it was built with."""
        heads = {project: git(repo, "rev-parse", "HEAD").strip() for project, repo in self.repos.items()}
        with (self.repos["logis-center"] / "apps/desktop/Cargo.toml").open("a", encoding="utf-8") as file:
            for project in ("premium-discount", "louis-vision"):
                file.write(f'{project} = {{ git = "https://github.com/Qntology/{project}", rev = "{heads[project]}" }}\n')
        git(self.repos["logis-center"], "add", ".")
        git(self.repos["logis-center"], "commit", "-qm", "pins")
        return {**heads, "logis-center": git(self.repos["logis-center"], "rev-parse", "HEAD").strip()}

    def run_it(self, name="run.log", header=None, **stages):
        """A run of the relay, entered in the card like the run of any scenario."""
        run = self.log(name, **{"look": (3, 3), "read": (9, 10), "split": (4, 8), **stages})
        text = (self.base / name).read_text(encoding="utf-8")
        (self.base / name).write_text((header or scenario_run.version(self.repos["logis-center"])) + "\n" + text, encoding="utf-8")
        self.write_card(JOINED, nn=run)

    def test_a_benchmark_is_an_axis_one_level_above_and_what_is_not_in_the_relay_is_no_stage(self):
        world = self.world()
        axis = world.axes[JOINED]
        self.assertEqual([(stage["stage"], stage.get("leg")) for stage in axis["flow"]], [("look", "joined.1"), ("read", "joined.2"), ("split", "joined.3")])
        self.assertEqual((axis["relies_on"], world.repo(JOINED), world.above("logis-center.pages")), (["louis-vision.find", "logis-center.pages"], self.base, [JOINED]))
        self.assertNotIn(JOINED, world.children)
        self.bench(ways={"one": {"legs": ["joined.1"]}, "two": {"legs": ["joined.2"]}})
        self.assertEqual(self.world().axes[JOINED]["flow"][0]["stage"], relay.CHOOSE, "with two ways somebody has to choose")

    def test_the_parent_walks_the_same_steps_and_hands_a_broken_leg_down(self):
        heads = self.pin()
        self.run_it()
        self.assertEqual(self.advance(JOINED), "plan")
        parent, child = self.tracks[JOINED], self.tracks["logis-center.pages"]
        self.assertEqual((parent["broken"][0], parent["seen"]["versions"]), ("read", heads))
        self.stops("joined.2 breaks first, and a leg is repaired by the axis it belongs to", self.advance, JOINED)
        self.write_card(JOINED, claim="gain", change={"stage": "read", "layer": "rule", "files": ["ways/x.py"]})
        self.stops("the parent changes only how the three are put together", self.advance, JOINED)
        axis = relay.hand_down(self.tracks, self.world(), "joined.2", "rows run together where a line is missing", NOW)
        loop_state.handed(parent, self.world(), "joined.2", axis, NOW)
        self.assertEqual((axis, child["inbox"][0]["from"], parent["history"][-1]["decision"], parent["round"]["id"]), ("logis-center.pages", "joined.2", "handed down", "R002"))
        rows = {row["axis"]: row for row in loop_state.next_actions(self.world(), self.tracks, [], now=NOW)}
        self.assertEqual((rows[JOINED]["kind"], rows["logis-center.pages"]["kind"]), ("waits", "step"), "it would only measure the same again")

    def test_a_repair_below_calls_the_parent_again_only_if_the_answers_changed(self):
        for new_answers, called in ((False, []), (True, [JOINED])):
            self.tracks[JOINED]["recheck"] = []
            self.tracks["logis-center.pages"]["history"] = [{"round": "R001", "decision": "fix", "loop_id": "IL-9", "stage": "read", "new_answers": new_answers}]
            self.assertEqual(loop_state.spread(self.tracks, self.world(), "logis-center.pages", NOW), called)
            self.assertEqual([row["because"] for row in self.tracks[JOINED]["recheck"]], ["IL-9 in logis-center.pages"] * len(called))

    def test_a_repair_at_a_leg_of_the_relay_calls_it_again_whatever_the_card_says_of_benchmarks(self):
        """ "No public benchmark is touched" was true, and nobody asked the relay again whose own leg had just got better."""
        child = self.tracks["logis-center.pages"]
        for before, after, called in ((9, 10, [JOINED]), (10, 10, [])):
            self.tracks[JOINED]["recheck"], child["round"], child["history"] = [], {**loop_state.new_track("logis-center.pages", "rule")["round"], "card": "rounds/logis-center.pages-R001.json"}, []
            runs = {part: self.log(f"{part}.log", read=(right, 10), split=(8, 8)) for part, right in (("nn", before), ("nn_after", after))}
            self.write_card("logis-center.pages", **runs, change={"stage": "read", "files": ["crates/lc-read/src/lib.rs"]}, dev={"unaffected": "no benchmark passes this code"})
            world = self.world()
            world.decision = lambda track: {"decision": "fix", "loop_id": "IL-9"}
            loop_state._close(child, world, world.card(child), NOW)
            self.assertEqual((child["history"][-1]["new_answers"], child["history"][-1]["changed"]), (False, ["read"] if called else []))
            self.assertEqual(loop_state.spread(self.tracks, world, "logis-center.pages", NOW), called)

    def test_a_repair_the_parent_asked_for_always_comes_back_to_it(self):
        """The card says that no benchmark is touched, because the axis has none. The relay that showed the failure still has to look."""
        relay.hand_down(self.tracks, self.world(), "joined.3", "rows run together", NOW)
        child = self.tracks["logis-center.pages"]
        loop_state.hand_over(self.tracks, self.world(), "logis-center.pages", "louis-vision.find", "the lines come in the wrong order", NOW, "joined.3")
        below = self.tracks["louis-vision.find"]
        self.assertEqual((below["inbox"][0]["trail"], child["inbox"]), (["joined.3", "logis-center.pages"], []), "passed on, so it no longer holds up what the axis finds itself")
        self.assertEqual(relay.waits_for(self.tracks, JOINED), ["louis-vision.find"], "it waits for whoever has it now")
        below["round"]["for"], below["inbox"] = [{"from": "logis-center.pages", "trail": below["inbox"][0]["trail"]}], []
        self.write_card("louis-vision.find", change={"stage": "look", "files": ["crates/lv-see/src/lib.rs"]}, dev={"unaffected": "no benchmark"})
        world = self.world()
        world.decision = lambda track: {"decision": "fix", "loop_id": "IL-9"}
        loop_state._close(below, world, world.card(below), NOW)
        self.assertEqual((below["history"][-1]["new_answers"], below["history"][-1]["asked_by"]), (False, ["joined.3", "logis-center.pages"]))
        self.assertEqual(sorted(loop_state.spread(self.tracks, world, "louis-vision.find", NOW)), [JOINED, "logis-center.pages"])
        self.assertEqual([row["because"] for row in self.tracks[JOINED]["recheck"]], ["IL-9 in louis-vision.find"])
        world.axes["logis-center.pages"]["relies_on"] = []
        self.assertIn("logis-center.pages", loop_state.spread(self.tracks, world, "louis-vision.find", NOW), "it passed the failure on, so it looks again also when it does not stand on that axis")

    def test_who_asked_is_remembered_until_there_is_a_repair(self):
        """Two tries with one layer did not help. With the next layer nobody knew any more that a relay was waiting for the repair."""
        below, asked = self.tracks["louis-vision.find"], [{"from": "joined.3", "trail": ["joined.3"]}]
        first = below["round"]["layer"]
        below["round"]["for"], below["step"] = asked, "plan"
        for number in range(loop_state.TRIES):
            loop_state.fail(below, self.world(), f"no gain with try {number}", NOW)
        self.assertNotEqual(below["round"]["layer"], first)
        self.assertEqual((below["round"]["id"], below["round"].get("for"), relay.waits_for(self.tracks, JOINED)), ("R002", asked, ["louis-vision.find"]))
        loop_state._end(below, {"decision": "fix"}, first, NOW)
        self.assertNotIn("for", below["round"], "what was repaired is not asked for any more")

    def test_nobody_waits_for_an_axis_that_has_run_out_of_layers(self):
        """Every layer had failed and the axis rested. It kept the request, so two relays waited without end and `next` never offered their own broken stages."""
        below, asked = self.tracks["louis-vision.find"], [{"from": "joined.3", "trail": ["joined.3"]}]
        below["round"]["for"] = asked
        while not below.get("parked"):
            below["step"] = "plan"
            loop_state.fail(below, self.world(), "no gain", NOW)
        self.assertEqual((below["parked"]["waits_for"], below["round"]["for"], relay.waits_for(self.tracks, JOINED)), ("new-approach", asked, []), "the request stays, and nobody waits")
        below.pop("parked")
        self.assertEqual(relay.waits_for(self.tracks, JOINED), ["louis-vision.find"], "a new idea came up")

    def test_an_answer_of_an_unknown_version_does_not_count(self):
        self.pin()
        for header, about in (("OFFLINE RUN", "does not say which version"), (f"VERSION logis-center {'a' * 40} with 2 changed files", "no commit has"), (f"VERSION premium-discount {'a' * 40}", "which logis-center answered")):
            self.run_it(header=header)
            self.stops(about, self.advance, JOINED)
        (self.repos["logis-center"] / "apps/desktop/src/lib.rs").write_text("pub fn run() {}\n", encoding="utf-8")
        self.assertRegex(scenario_run.version(self.repos["logis-center"]), r"^VERSION logis-center [0-9a-f]{40} with 1 changed files$")

    def test_the_parent_may_call_a_library_itself_but_only_the_code_of_the_stage(self):
        leg = {"axis": "logis-center.pages", "stage": "split", "truth": "t", "state": "조합", "call": "crates/lc-read/examples/split.rs"}
        file = self.repos["logis-center"] / leg["call"]
        self.bench(legs=[leg])
        self.assertIn("name the file of the program", "\n".join(relay.problems(self.world())))
        file.parent.mkdir(parents=True)
        file.write_text("fn main() { my_own_split(); }", encoding="utf-8")
        self.assertIn("does not call split", "\n".join(relay.problems(self.world())))
        file.write_text("fn main() { lc_read::split(); }", encoding="utf-8")
        self.assertNotIn("split", "\n".join(row for row in relay.problems(self.world()) if "call" in row))
        self.assertTrue(self.world().ways(JOINED)["split"], "then a repair of the project moves the benchmark")
        self.bench(legs=[{**leg, "state": "시험"}])
        self.assertEqual(self.world().ways(JOINED)["split"], [])
        self.assertIn("no repair of a project moves it", relay.blind_spots(self.world().benchmarks)[0])

    def test_a_library_has_several_doors_to_one_heart(self):
        """The benchmark calls main_html, the app without_frame, and one choice of the text stands behind both. The heart is the stage; by which door somebody
        comes does not matter, as a repair of the heart moves both."""
        heart = {"stage": "heart", "code": "crates/lc-read/src/lonely.rs::fn inner", "does": "d"}
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"].append(heart))
        leg = {"axis": "logis-center.pages", "stage": "heart", "truth": "t", "state": "조합", "call": "crates/lc-read/examples/heart.rs"}
        file = self.repos["logis-center"] / leg["call"]
        file.parent.mkdir(parents=True)
        self.bench(legs=[leg])
        for calls, refused in (("lc_read::lonely::body();", False), ("my_own();", True)):
            file.write_text(f"fn main() {{ {calls} }}", encoding="utf-8")
            self.assertEqual(any("does not call inner" in text for text in relay.problems(self.world())), refused, calls)

    def test_a_leg_counted_under_another_name_is_called_too(self):
        """The assignment of premium-discount is counted as 필드에 배정 of logis-center. Three repairs at that stage called nobody, and the relay kept its old answer."""
        self.bench(legs=[{"axis": "premium-discount.judge", "stage": "gain", "state": "앱", "truth": "t", "counted_as": "split"}])
        benchmarks = self.world().benchmarks
        for axis, stage, called in (("logis-center.pages", "split", True), ("premium-discount.judge", "gain", True), ("logis-center.pages", "read", False)):
            self.assertEqual(relay.runs_over(benchmarks, JOINED, axis, [stage]), called, stage)

    def test_a_waiting_relay_still_says_what_it_has(self):
        """While it waited for a repair `next` was silent about it: not that a newer run lay in its card, and not that its job had died in the night."""
        relay.hand_down(self.tracks, self.world(), "joined.2", "rows run together", NOW)

        def said():
            return next(row for row in loop_state.next_actions(self.world(), self.tracks, [], now=NOW) if row["axis"] == JOINED)
        self.assertEqual((said()["kind"], "does not know" in said()["do"]), ("waits", False))
        self.run_it("newer.log")
        self.assertIn(f"does not know (newer.log): loop.py advance {JOINED}", said()["do"])
        log = self.base / "job.log"
        log.write_text("page 1", encoding="utf-8")
        os.utime(log, (NOW.timestamp() - 3600,) * 2)
        self.tracks[JOINED]["job"] = {"what": "w", "log": str(log), "done_text": "DONE", "restart": "bash run.sh", "silent_minutes": 30, "started": NOW.isoformat()}
        self.assertEqual(said()["kind"], "restart")

    def test_the_parent_does_its_own_work_while_a_child_is_at_another(self):
        """What the choice of the way loses is the parent's to repair. Three relays stood there for days and only said that they wait for a child."""
        relay.hand_down(self.tracks, self.world(), "joined.2", "rows run together", NOW)
        self.tracks[JOINED].update(step="plan", broken=[relay.CHOOSE, "3 of 9 checks fail"])
        kinds = {row["axis"]: row["kind"] for row in loop_state.next_actions(self.world(), self.tracks, [], now=NOW)}
        self.assertEqual(kinds[JOINED], "step")

    def test_a_run_that_holds_the_repair_has_seen_it(self):
        """The evidence was written 38 seconds before the decision about the very program that had been asked, and all was to be asked again."""
        heads = self.pin()
        self.run_it()
        os.utime(self.base / "run.log", (NOW.timestamp(),) * 2)
        call = {"because": "IL-9 in logis-center.pages", "since": later(days=9).isoformat()}
        self.tracks[JOINED]["recheck"] = [{**call, "held_by": "f" * 40}]
        self.stops("run the scenario again", self.advance, JOINED)
        self.tracks[JOINED]["recheck"] = [{**call, "held_by": heads["logis-center"]}]
        self.assertEqual((self.advance(JOINED), self.tracks[JOINED]["recheck"]), ("plan", []))

    def test_a_relay_that_was_answered_with_a_repair_is_not_called_for_it(self):
        heads, child = self.pin(), self.tracks["logis-center.pages"]
        self.tracks[JOINED]["seen"] = {"level": 1, "stages": {}, "log": "x", "versions": heads}
        for held_by, called in ((heads["logis-center"], []), ("f" * 40, [JOINED])):
            child["history"] = [{"round": "R001", "decision": "fix", "loop_id": "IL-9", "stage": "read", "new_answers": True, "held_by": held_by}]
            self.assertEqual(loop_state.spread(self.tracks, self.world(), "logis-center.pages", NOW), called)

    def test_the_documents_and_the_legs_say_the_same(self):
        self.assertEqual(relay.problems(self.world()), [])
        self.write_documents(lambda rows: [(1, "louis-vision.find", "find", "앱"), (2, "logis-center.pages", "read", "시험"), *rows[2:3], (9, "logis-center.pages", "read", "앱")])
        said = "\n".join(relay.problems(self.world()))
        for about in ("joined.1 belongs to louis-vision.find · look, not to louis-vision.find · find", "joined.2 is 앱, not 시험", "HARNESS.md does not have joined.4", "HARNESS.md has joined.9"):
            self.assertIn(about, said)
        (self.repos["louis-vision"] / "HARNESS.md").write_text("nothing about legs", encoding="utf-8")
        self.assertIn("louis-vision/HARNESS.md does not have joined.1", "\n".join(relay.problems(self.world())))
        self.assertTrue(any("joined" in text for text in harness.wrong(self.world(), self.tracks)), "it stands before every project")

    def test_a_leg_no_app_gets_to_is_not_called_one_of_an_app(self):
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"].append({"stage": "body", "code": "crates/lc-read/src/lonely.rs::fn body", "does": "d"}))
        self.bench(legs=[("logis-center.pages", "body", "앱"), {"axis": "logis-center.pages", "stage": "nowhere", "truth": "", "state": "x"}], ways={"w": {"legs": ["joined.7"]}})
        said = "\n".join(relay.problems(self.world()))
        for about in ("no app gets to logis-center.pages · body", "nowhere is not a stage", "how the truth", "the state is one of", "the way w runs over joined.7"):
            self.assertIn(about, said)

    def test_no_case_of_a_benchmark_goes_down_with_a_failure(self):
        self.tracks["louis-vision.find"]["parked"] = {"waits_for": "new-approach", "why": "w"}
        self.assertEqual(relay.hand_down(self.tracks, self.world(), "joined.1", "small signs beside large ones", NOW), "louis-vision.find")
        item = self.tracks["louis-vision.find"]["inbox"][0]
        self.assertEqual((item["from"], item["what"], item["check"], item["trail"]), ("joined.1", "look: small signs beside large ones", None, ["joined.1"]))
        self.assertNotIn("parked", self.tracks["louis-vision.find"])
        for what, about in (("page https://shop.example/1 is wrong", "names a case"), ("0123456789ab fails", "names a case"), (" ", "what kind")):
            with self.assertRaisesRegex(ValueError, about):
                relay.hand_down(self.tracks, self.world(), "joined.2", what, NOW)

    def test_a_case_is_known_by_other_spellings_and_on_every_way_down(self):
        """An address without https://, a number in capitals and the name of a task went down, and between two axes nobody looked at all."""
        folder = self.base / "suites" / "shop"
        folder.mkdir(parents=True)
        (folder / "task_catalog.json").write_text(json.dumps({"tasks": [{"id": "buy_monitor"}, {"id": "008"}]}), encoding="utf-8")
        for what in ("the page of shop.example.com is wrong", "4A8F9C12E03B45D1 fails", "Buy_Monitor finds no button", "https://a.b/c"):
            with self.assertRaisesRegex(ValueError, "names a case"):
                relay.hand_down(self.tracks, self.world(), "joined.1", what, NOW)
            self.stops("names a case", loop_state.hand_over, self.tracks, self.world(), "logis-center.pages", "louis-vision.find", what)
        for what in ("small signs, 1,552 of 17,424 (9%)", "see lib.rs and logic.md, webmainbench.3", "the first 008 of a number", "values like e.g. 12.5 CBM"):
            relay.hand_down(self.tracks, self.world(), "joined.1", what, NOW)

    def test_the_parent_takes_its_turn_like_the_others(self):
        for number, key in enumerate(("premium-discount.judge", "louis-vision.find", "logis-center.pages", JOINED)):
            self.tracks[key]["turn"] = later(days=number).isoformat()
        order = [row["axis"] for row in loop_state.next_actions(self.world(), self.tracks, [], now=NOW)]
        self.assertEqual(order, ["premium-discount.judge", "louis-vision.find", "logis-center.pages", JOINED])

    def test_the_four_documents_of_this_repository_agree(self):
        world = loop_state.World(Path(__file__).resolve().parents[1])
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        self.assertEqual(relay.problems(world), [])


if __name__ == "__main__":
    unittest.main()
