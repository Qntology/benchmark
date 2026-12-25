import json
import subprocess
import unittest
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import NOW, LoopWorld, git  # noqa: E402

from benchloop import harness, loop_state, relay, scenario_run  # noqa: E402

LEGS = [("louis-vision.find", "look", "앱"), ("logis-center.pages", "read", "앱"), ("logis-center.pages", "split", "앱"), ("premium-discount.judge", "slices", "후보")]


class RelayTests(LoopWorld):
    def setUp(self):
        super().setUp()
        self.bench()
        self.write_documents()

    def bench(self, **more):
        loop_state.save(self.base / "benchmarks", "joined", {"axis": "logis-center.pages", "answered_by": "logis-center",
                                                             "legs": [{"axis": axis, "stage": stage, "truth": "t", "state": state} for axis, stage, state in LEGS], **more})

    def table(self, rows):
        return "\n".join(["| 마디 | 갈래 | 참값 | 지금 |", "|---|---|---|---|", *(f"| `joined.{n}` | {axis} · {stage} | how | {state}. more |" for n, axis, stage, state in rows)]) + "\n"

    def write_documents(self, change=lambda rows: rows):
        rows = [(n, axis, stage, state) for n, (axis, stage, state) in enumerate(LEGS, 1)]
        (self.base / "HARNESS.md").write_text(self.table(change(rows)), encoding="utf-8")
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

    def card(self, header=None, **stages):
        run = self.log("run.log", **{"look": (3, 3), "read": (9, 10), "split": (4, 8), **stages})
        text = (self.base / "run.log").read_text(encoding="utf-8")
        (self.base / "run.log").write_text((header or scenario_run.version(self.repos["logis-center"])) + "\n" + text, encoding="utf-8")
        run["stages"]["slices"] = {"not_measured": "not in this relay yet"}
        file = self.base / "parents" / "joined-P001.json"
        file.parent.mkdir(exist_ok=True)
        file.write_text(json.dumps({"relay": "joined", "number": "P001", "run": run}), encoding="utf-8")
        return file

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
        self.bench(legs=[{"axis": "logis-center.pages", "stage": "body", "truth": "t", "state": "앱"}, {"axis": "logis-center.pages", "stage": "nowhere", "truth": "", "state": "x"}])
        said = "\n".join(relay.problems(self.world()))
        for about in ("no app gets to logis-center.pages · body", "nowhere is not a stage", "how the truth", "the state is one of"):
            self.assertIn(about, said)

    def test_a_relay_says_who_answered_and_where_it_broke_first(self):
        heads = self.pin()
        found = relay.accept(world := self.world(), "joined", self.card(), NOW)
        self.assertEqual((found["versions"], found["first_broken"], found["blind_before"]), (heads, "joined.2", []))
        self.assertEqual(found["seen"], {"joined.1": [3, 3], "joined.2": [9, 10], "joined.3": [4, 8]})
        self.assertEqual(world.benchmarks["joined"]["relay"]["card"], "parents/joined-P001.json")
        self.assertIn("loop.py hand joined.2", "\n".join(relay.show(world, "joined")))

    def test_an_answer_of_an_unknown_version_does_not_count(self):
        self.pin()
        for header, about in (("OFFLINE RUN", "does not say which version"), (f"VERSION logis-center {'a' * 40} with 2 changed files", "no commit has"), (f"VERSION premium-discount {'a' * 40}", "which logis-center answered")):
            with self.assertRaisesRegex(ValueError, about):
                relay.accept(self.world(), "joined", self.card(header), NOW)
        (self.repos["logis-center"] / "apps/desktop/src/lib.rs").write_text("pub fn run() {}\n", encoding="utf-8")
        self.assertRegex(scenario_run.version(self.repos["logis-center"]), r"^VERSION logis-center [0-9a-f]{40} with 1 changed files$")

    def test_a_leg_is_measured_or_says_why_not(self):
        self.pin()
        file = self.card()
        card = json.loads(file.read_text(encoding="utf-8"))
        card["run"]["stages"].pop("slices")
        card["run"]["stages"]["look"]["passed"] = 2
        file.write_text(json.dumps(card), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "slices has no result"):
            relay.accept(self.world(), "joined", file, NOW)

    def test_a_failure_goes_straight_to_the_axis_of_the_leg_but_no_case_does(self):
        self.tracks["louis-vision.find"]["parked"] = {"waits_for": "new-approach", "why": "w"}
        self.assertEqual(relay.hand_down(self.tracks, self.world(), "joined.1", "small signs beside large ones", NOW), "louis-vision.find")
        item = self.tracks["louis-vision.find"]["inbox"][0]
        self.assertEqual((item["from"], item["what"], item["check"]), ("joined.1", "look: small signs beside large ones", None))
        self.assertNotIn("parked", self.tracks["louis-vision.find"])
        for what, about in (("page https://shop.example/1 is wrong", "names a case"), ("0123456789ab fails", "names a case"), (" ", "what kind")):
            with self.assertRaisesRegex(ValueError, about):
                relay.hand_down(self.tracks, self.world(), "joined.2", what, NOW)

    def test_a_repair_below_calls_the_relay_again_only_if_an_app_answers(self):
        self.pin()
        world = self.world()
        self.assertEqual([name for name, _ in relay.due(world.benchmarks)], ["joined"], "never counted")
        relay.accept(world, "joined", self.card(), NOW)
        self.assertEqual(relay.due(world.benchmarks), [])
        self.assertEqual(relay.moved(world.benchmarks, "premium-discount.judge", "slices", "IL-1"), [], "this leg is not in the app")
        self.assertEqual(relay.moved(world.benchmarks, "logis-center.pages", "read", "IL-2"), ["joined"])
        self.assertIn("IL-2", relay.due(world.benchmarks)[0][1])
        world.benchmarks["joined"]["answered_by"] = "test program"
        self.assertEqual(relay.due(world.benchmarks), [])
        self.assertIn("no repair of a project moves it", relay.blind_spots(world.benchmarks)[0])

    def test_a_relay_waits_for_the_open_rounds_and_never_takes_a_turn(self):
        rows = loop_state.next_actions(self.world(), self.tracks, [], now=NOW)
        self.assertEqual([row["kind"] for row in rows].count("relay"), 1)
        self.tracks["premium-discount.judge"]["step"] = "plan"
        kinds = [(row["kind"], row["axis"]) for row in loop_state.next_actions(self.world(), self.tracks, [], now=NOW)]
        self.assertLess(kinds.index(("step", "premium-discount.judge")), kinds.index(("relay", "joined")))

    def test_the_four_documents_of_this_repository_agree(self):
        world = loop_state.World(Path(__file__).resolve().parents[1])
        if not all(Path(profile["repo"]).is_dir() for profile in world.profiles.values()):
            self.skipTest("the checkouts of the three projects are not on this machine")
        self.assertEqual(relay.problems(world), [])


if __name__ == "__main__":
    unittest.main()
