import copy
import json
import math
import random
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import ROOT, LoopWorld, git  # noqa: E402

from benchloop import loop_state  # noqa: E402
from benchloop.round_card import by_chance, check, first_broken, freeze, frozen, mark_used, measured_stages, used_before, weighed  # noqa: E402

KEY, FILE = "logis-center.pages", "crates/lc-read/src/lib.rs"


class RoundCard(LoopWorld):
    """One round on the axis read -> split; one of two checks of split fails."""

    def setUp(self):
        super().setUp()
        self.freezes = self.base / "freezes.jsonl"
        self.card = {"round": "R001", "project": "logis-center", "axis": "pages", "weakness": "rows run together", "claim": "gain",
                     "benchmark": "wmb-official", "data": "wmb", "why_this_benchmark": "it needs the same split", "nn": self.log("nn.log", read=(5, 5), split=(1, 2)),
                     "change": {"stage": "split", "layer": "rule", "files": [FILE], "base_commit": "HEAD"}}

    def problems(self, phase="plan", **changes):
        card, world = copy.deepcopy(self.card), self.world()
        for path, value in changes.items():
            *way, last = path.split("__")
            part = card
            for key in way:
                part = part[key]
            part[last] = value
        return check(card, phase, axis=world.axes[KEY], ways=world.ways(KEY), repo=self.repos["logis-center"], base=self.base, freezes=self.freezes)

    def change_code(self, text="pub mod lonely;\n\npub fn read() {}\n\npub fn split() {\n    keeps();\n}\n\nfn keeps() {}\n"):
        (self.repos["logis-center"] / FILE).write_text(text, encoding="utf-8")

    def finished(self, claim="gain"):
        """The same round after the change was made, built and measured again."""
        self.change_code()
        self.card.update(claim=claim, answers=self.program(), nn_after=self.log("nn2.log", read=(5, 5), split=(2, 2)), dev=self.scores())
        self.card["change"].update(tests=["keeps"], fires=["keeps"])

    def assertStops(self, problems, about):
        self.assertTrue(any(about in p for p in problems), problems)

    def test_a_change_that_never_ran_has_not_made_anything_better(self):
        """RSIBench E.2.1: 33 to 35 of 45 with a repaired branch that no passing run entered, and 25 to 22 on the tasks kept aside."""
        self.finished("fix")
        self.assertEqual(self.problems("compare"), [])
        self.assertStops(self.problems("compare", change__fires=[]), "change.fires: name what only the changed code writes")
        self.assertStops(self.problems("compare", change__fires=["elsewhere"]), "change.fires: elsewhere is not in a changed file")
        log = self.base / "nn2.log"
        log.write_text(log.read_text(encoding="utf-8").replace("FIRED keeps: 3 times in 2 of 4", "FIRED keeps: 0 times in 0 of 4"), encoding="utf-8")
        self.assertStops(self.problems("compare"), "keeps was never written in nn_after, so this part of the change did nothing there")
        self.assertEqual(self.problems("compare", change__silent="it only leaves out a wrong value; the test keeps shows it"), [])

    def test_a_simpler_way_that_stepped_in_is_not_the_stage(self):
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"][0].update(substitute=["cut at blanks instead"]))
        self.assertEqual(self.problems(), [])
        with (self.base / "nn.log").open("a", encoding="utf-8") as log:
            log.write("no line in run.log: cut at blanks instead\n")
        self.assertEqual(self.problems(), [], "the evidence says that it did not happen")
        with (self.base / "nn.log").open("a", encoding="utf-8") as log:
            log.write("no model for this language, cut at blanks instead\n")
        self.assertStops(self.problems(), "nn: read: something else took its place (cut at blanks instead)")
        self.assertEqual(self.problems(nn__substitutes={"read": "the model waits for the user's word on a download"}), [])

    def test_an_understood_round_may_start_and_be_decided(self):
        self.assertEqual(self.problems(), [])
        self.finished()
        for phase in ("change", "compare"):
            self.assertEqual(self.problems(phase), [])
        self.assertStops(self.problems("decide"), "freeze the card")
        freeze(self.card, self.freezes)
        self.assertEqual(self.problems("decide"), [])
        self.assertStops(self.problems("decide", weakness="another"), "changed after it was frozen")
        with self.assertRaises(ValueError):
            freeze(self.card, self.freezes)

    def test_another_axis_with_the_same_number_is_another_card(self):
        freeze(self.card, self.freezes)
        other = {**self.card, "axis": "fields"}
        self.assertIsNone(frozen(other, self.freezes))
        freeze(other, self.freezes)
        self.assertEqual(frozen(self.card, self.freezes)["sha256"] == frozen(other, self.freezes)["sha256"], False)

    def test_no_scenario_no_round(self):
        self.assertStops(self.problems(nn=None), "run an N:N scenario first")
        self.assertStops(self.problems(nn__log="missing.log"), "does not exist")
        self.assertStops(self.problems(claim="improvement"), "claim")

    def test_results_are_read_from_the_log(self):
        self.assertStops(self.problems(nn__stages__split={"passed": 2, "total": 2}), "the line of the log")
        self.assertStops(self.problems(nn__stages__split={"passed": 2, "total": 2, "quote": "split: 2 of 2"}), "the line of the log")
        self.assertStops(self.problems(nn__stages__read={"passed": 4, "total": 5, "quote": "read: 5 of 5"}), "do not occur in quote")
        self.assertStops(self.problems(nn__stages__split={"tests": ["keeps", "never_ran"]}), "no result for the test never_ran")

    def test_a_stage_without_a_result_must_say_why(self):
        half = {"split": self.card["nn"]["stages"]["split"]}
        self.assertStops(self.problems(nn__stages=half), "read has no result")
        self.assertEqual(self.problems(nn__stages={**half, "read": {"not_measured": "needs the GPU"}}), [])

    def test_a_model_has_to_leave_a_line_in_the_log(self):
        model = {"name": "embeddinggemma-2", "path": str(self.base)}
        self.assertStops(self.problems(nn__models=[model]), "nothing in the log shows")
        self.assertStops(self.problems(nn__models=[{**model, "seen": "embedder=gemma"}]), "nothing in the log shows")
        self.assertEqual(self.problems(nn__models=[{**model, "seen": "split: 1 of 2"}]), [])
        self.assertStops(self.problems(nn__models=None), "list the local models")

    def test_the_app_itself_has_to_speak_about_a_stage(self):
        log = self.base / "words.log"
        part = {"scenario": "s", "command": "c", "log": "words.log", "stages": {"split": {"passed": 4, "total": 4, "quote": "STAGE split: 4 of 4"}}}
        flow = [{"stage": "split", "trace": ["[ROWS]", "Selector configured"]}]
        for text, stops in (("STAGE split: 4 of 4\n", True), ("no line in run.log: [ROWS]\nSTAGE split: 4 of 4\n", True), ("[ROWS] 12\nSTAGE split: 4 of 4\n", False), ("Selector configured as 'tr'\nSTAGE split: 4 of 4\n", False)):
            log.write_text(text, encoding="utf-8")
            _, problems = measured_stages(part, flow, self.base, "nn")
            self.assertEqual(any("the app itself wrote nothing" in problem for problem in problems), stops, text)

    def test_an_app_that_refuses_speaks_too_but_gets_nothing_for_it(self):
        log, flow = self.base / "no.log", [{"stage": "play", "trace": ["[PLAY]"]}]
        log.write_text('game_play {"error": "unknown command game_play"}\nSTAGE play: 0 of 13\nSTAGE play: 3 of 13\n', encoding="utf-8")
        for passed, refused, stops in ((0, "unknown command game_play", False), (3, "unknown command game_play", True), (0, "something it never said", True), (0, "", True)):
            part = {"scenario": "s", "command": "c", "log": "no.log", "models": [], "stages": {"play": {"passed": passed, "total": 13, "quote": f"STAGE play: {passed} of 13", "refused": refused}}}
            _, problems = measured_stages(part, flow, self.base, "nn")
            self.assertEqual(any("the app itself wrote nothing" in problem for problem in problems), stops, (passed, refused))

    def test_the_earliest_broken_stage_is_worked_out(self):
        flow, all_ways = [{"stage": "read"}, {"stage": "split"}], {"read": ["app"], "split": ["app"]}
        self.assertEqual(first_broken(flow, {"read": (4, 5), "split": (0, 5)}, all_ways), ("read", "1 of 5 checks fail"))
        self.assertEqual(first_broken(flow, {"read": (5, 5), "split": (5, 5)}, {**all_ways, "split": []}), ("split", "no app gets there"))
        self.assertIsNone(first_broken(flow, {"read": (5, 5)}, all_ways))
        self.assertStops(self.problems(nn=self.log("both.log", read=(4, 5), split=(1, 2))), "read breaks first")
        self.assertEqual(self.problems(nn=self.log("both.log", read=(4, 5), split=(1, 2)), change__why_not_first_broken="read is being fixed elsewhere"), [])

    def test_code_no_app_reaches_is_not_an_improvement(self):
        self.finished()
        (self.repos["logis-center"] / "apps/desktop/src/lib.rs").write_text("pub fn run() {\n    lc_read::read();\n}\n", encoding="utf-8")
        self.assertStops(self.problems("change"), "Connect it first")

    def test_something_learned_that_no_user_gets_is_not_taken_over(self):
        """A head was adopted that lies on one machine, and the app that people install went on with its list of words."""
        self.finished("fix")
        part, learned = {"file": "eye.f32", "tests": ["keeps"], "reaches": "only here"}, {"change__layer": "distill", "change__part": "eye.f32"}
        loop_state.save(self.base / "harness", "parts", [part])
        self.assertStops(self.problems("change", change__layer="distill"), "name the learned part")
        self.assertEqual(self.problems("change", **learned), [])
        self.assertStops(self.problems("compare", **learned), "no user gets what was measured")
        loop_state.save(self.base / "harness", "parts", [{**part, "reaches": "program"}])
        self.assertEqual(self.problems("compare", **learned), [])

    def test_a_change_stays_inside_its_axis(self):
        self.assertStops(self.problems(change__files=["../elsewhere.rs"]), "outside the project")
        self.assertStops(self.problems(change__files=["apps/desktop/src/lib.rs"]), "does not belong to this axis")
        self.assertStops(self.problems(change__layer="local-model"), "change.layer")

    def test_a_model_experiment_is_not_a_project(self):
        self.assertStops(self.problems(project="qwen4"), "model experiment")
        self.finished()
        self.assertStops(self.problems("change", answers__models=[{"name": "qwen4-35b", "path": str(self.base)}]), "does not answer")
        self.assertStops(self.problems("change", answers__models=[{"name": "embeddinggemma-2", "path": "gone"}]), "not on this machine")
        self.assertEqual(self.problems("change", answers__models=[{"name": "Qwen3.5-2B", "path": str(self.base)}]), [])
        self.assertStops(self.problems("decide", answers__ran_without_helper_keys=False), "helper_keys")

    def test_the_answers_come_from_the_changed_program(self):
        self.finished()
        os.utime(self.base / "main.exe", (1, 1))
        self.assertStops(self.problems("decide"), "build it again")
        self.assertStops(self.problems("decide", answers__sha256="0"), "does not match")

    def test_nothing_changed_or_the_scenario_got_worse(self):
        self.finished()
        self.assertStops(self.problems("compare", nn_after=self.log("nn3.log", read=(4, 5), split=(2, 2))), "read got worse")
        self.assertStops(self.problems("compare", nn_after=self.log("nn3.log", read=(5, 5), split=(1, 1))), "split got worse or was not measured")
        self.assertStops(self.problems("compare", nn_after=self.log("nn3.log", read=(5, 9), split=(2, 2))), "read got worse")
        self.assertEqual(self.problems("compare", nn_after=self.log("nn3.log", read=(9, 9), split=(2, 2))), [])
        self.assertStops(self.problems("compare", nn_after__log="nn.log"), "its own run")
        git(self.repos["logis-center"], "checkout", "-q", "--", FILE)
        self.assertStops(self.problems("decide"), "is the same as in HEAD")

    def in_two_worlds(self, name, lists, pages):
        """The stage read, counted once on lists and once on single pages."""
        part = self.log(name, read=(1, 1), split=(2, 2) if name != "one.log" else (1, 2))
        lines = [f"STAGE read: {passed} of {total} {world}" for world, (passed, total) in (("lists", lists), ("pages", pages))]
        with (self.base / name).open("a", encoding="utf-8") as log:
            log.write("\n".join(["", *lines, ""]))
        part["stages"]["read"] = {"parts": [{"passed": passed, "total": total, "quote": line} for line, (passed, total) in zip(lines, (lists, pages))]}
        return part

    def test_what_one_world_gained_does_not_hide_what_another_lost(self):
        self.finished("fix")
        before = self.in_two_worlds("one.log", (585, 1120), (209, 213))
        why = {"change__why_not_first_broken": "split loses whole records"}
        self.assertEqual(self.problems("compare", nn=before, nn_after=self.in_two_worlds("two.log", (1113, 1120), (209, 213)), **why), [])
        self.assertStops(self.problems("compare", nn=before, nn_after=self.in_two_worlds("two.log", (1113, 1120), (207, 213)), **why), "read got worse in world 2")
        self.assertStops(self.problems("compare", nn=before, nn_after=self.log("nn4.log", read=(1333, 1333), split=(2, 2)), **why), "not measured in the same worlds")

    def named(self, name, right, *failed):
        """The stage read with the names of what failed."""
        part = self.log(name, read=(1, 1), split=(2, 2) if name != "one.log" else (1, 2))
        lines = f"STAGE read: {right} of {right + len(failed)} columns", f"FAILS read: {' | '.join(failed) or 'none'}"
        with (self.base / name).open("a", encoding="utf-8") as log:
            log.write("\n" + "\n".join(lines) + "\n")
        part["stages"]["read"] = {"passed": right, "total": right + len(failed), "quote": lines[0], **({"fails": list(failed)} if len(failed) <= 100 else {"fails_in_log": len(failed)})}
        return part

    def test_a_sum_that_rises_does_not_hide_what_was_lost(self):
        self.finished("fix")
        before, why = self.named("one.log", 6, "a Total", "b Total", "c Qty", "d Qty"), {"change__why_not_first_broken": "split loses whole records"}
        self.assertEqual(self.problems("compare", nn=before, nn_after=self.named("two.log", 9, "d Qty"), **why), [])
        lost = self.named("two.log", 8, "d Qty", "e Shipped on")
        self.assertStops(self.problems("compare", nn=before, nn_after=lost, **why), "read: 1 checks fail that did not fail before, whatever the others gained: e Shipped on")
        self.assertEqual(self.problems("compare", nn=before, nn_after={**lost, "newly_broken": {"read": "the label stands for two dates"}}, **why), [])
        self.assertStops(self.problems("compare", nn=before, nn_after={**lost, "newly_broken": {"split": "another stage"}}, **why), "did not fail before")
        many = [f"page {number}" for number in range(300)]  # so many names stand in the log only
        self.assertStops(self.problems("compare", nn=self.named("one.log", 6, *many), nn_after=self.named("two.log", 105, *many[:200], "page 7"), **why), "read: 1 checks fail that did not fail before, whatever the others gained: page 7")
        self.assertEqual(self.problems("compare", nn=self.named("one.log", 6, *many), nn_after=self.named("two.log", 106, *many[:200]), **why), [])

    def walked(self, name, worlds):
        """The stage read, seen by an app that decides itself where it looks, in every world on its own."""
        part, (right, total) = self.log(name, read=(1, 1), split=(2, 2) if name != "one.log" else (1, 2)), map(sum, zip(*worlds))
        quote, each = f"STAGE read: {right} of {total} blocks", " ".join(f"{a}/{b}" for a, b in worlds)
        with (self.base / name).open("a", encoding="utf-8") as log:
            log.write(f"\n{quote}\nEACH read: {each}\n")
        part["stages"]["read"] = {"passed": right, "total": total, "quote": quote, "each": each}
        return part

    def test_an_app_that_walks_by_itself_is_compared_world_by_world(self):
        self.finished("fix")
        before = self.walked("one.log", [(90, 100), (50, 60), (70, 80), (30, 40), (0, 0)])

        def compared(*worlds):
            return self.problems("compare", nn=before, nn_after=self.walked("two.log", worlds), change__why_not_first_broken="split loses whole records")

        self.assertEqual(compared((90, 100), (50, 60), (70, 80), (28, 38), (3, 4)), [], "one world was walked another way, that is no witness")
        self.assertEqual(compared((90, 100), (50, 60), (60, 80), (28, 38), (0, 0)), [], "nor are two: the same happens one time in four by chance")
        self.assertEqual(compared((95, 100), (52, 58), (76, 82), (34, 39), (0, 0)), [], "other looks, but better ones")
        self.assertStops(compared((85, 100), (46, 60), (66, 80), (30, 41), (0, 0)), "read got worse by 0.0")
        self.assertStops(compared((9, 10), (5, 6), (7, 8), (3, 4), (0, 0)), "read was looked at much less")
        self.assertStops(compared((90, 100), (50, 60), (70, 80)), "read was not measured in the same worlds")
        self.assertEqual([by_chance(gains) for gains in ([], [-1.0], [-1.0, -2.0, 0.0], [-1.0, -1.0, -1.0], [2.0, -1.0])], [1.0, 0.5, 0.25, 0.125, 0.75])
        self.assertAlmostEqual(by_chance([-1.0] * 16), 0.5 * math.erfc(4 / math.sqrt(2)), 12)
        made_up = self.walked("two.log", [(90, 100), (50, 60), (70, 80), (30, 40), (0, 0)])
        made_up["stages"]["read"]["each"] = "90/100 50/60 70/80 40/40 0/0"
        self.assertStops(self.problems("compare", nn=before, nn_after=made_up, change__why_not_first_broken="split loses whole records"), "each must stand in the log and add up")

    def test_a_world_says_as_much_as_it_has_seen(self):
        # Three sounds in one match do not outweigh a thousand in another.
        few_worse = [(2, 3)] * 6 + [(300, 1000)] * 12, [(0, 3)] * 6 + [(330, 1000)] * 12
        self.assertLess(sum(now / n - was / m for (was, m), (now, n) in zip(*few_worse)), 0)
        self.assertGreater(sum(weighed(*few_worse)), 0)
        self.assertAlmostEqual(sum(weighed([(5, 10)] * 3, [(4, 10)] * 3)), -0.3, 9)

    def test_ears_that_got_worse_are_found_and_ears_nobody_touched_seldom_blamed(self):
        dice = random.Random(5)

        def worlds(share: float, own: list[float]) -> list[tuple[int, int]]:
            sizes = [dice.choice((3, 8, 40, 200, 900)) for _ in own]
            return [(sum(dice.random() < min(max(share + off, 0), 1) for _ in range(size)), size) for size, off in zip(sizes, own)]
        blamed, found, found_before = 0, 0, 0
        for _ in range(200):
            own = [dice.gauss(0, 0.06) for _ in range(40)]
            first, same, worse = worlds(0.33, own), worlds(0.33, own), worlds(0.29, own)
            blamed += by_chance(weighed(first, same)) < 0.16
            found += by_chance(weighed(first, worse)) < 0.16
            found_before += by_chance([b / n - a / m for (a, m), (b, n) in zip(first, worse)]) < 0.16
        self.assertLess(blamed, 52)
        self.assertGreater(found, 150)
        self.assertGreater(found, found_before + 40)

    def test_a_rule_chosen_with_true_senses_has_to_win_with_its_own(self):
        """+2.54 points with true eyes, +0.21 +- 0.81 with its own (2026-12-28): the rule was taken over before anyone looked."""
        self.finished("fix")
        before = self.walked("one.log", [(5, 10), (4, 10), (6, 10), (3, 10), (5, 10)])
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"].update(told={"senses": ["people", "sounds"], "earns": "read"}))

        def compared(*worlds, **said):
            return self.problems("compare", nn=before, nn_after=self.walked("two.log", worlds), change__why_not_first_broken="split loses whole records", **said)

        better, same = [(7, 10), (6, 10), (7, 10), (5, 10), (6, 10)], [(7, 10), (3, 10), (6, 10), (2, 10), (6, 10)]
        self.assertStops(compared(*better), "change.chosen_when_told: name the senses")
        self.assertStops(compared(*better, change__chosen_when_told=["smell"]), "change.chosen_when_told: name the senses")
        self.assertEqual(compared(*same, change__chosen_when_told=[]), [])
        self.assertStops(compared(*same, change__chosen_when_told=["people"]), "chosen with the truth for people; with its own senses read moved by +0.0200 in the mean of 5 worlds")
        self.assertEqual(compared(*better, change__chosen_when_told=["people"]), [])
        summed = self.log("sum.log", read=(5, 5), split=(2, 2))
        self.assertStops(self.problems("compare", nn_after=summed, change__chosen_when_told=["people"]), "read was not measured in the same worlds")

    def test_a_model_that_came_between_the_two_runs_is_not_the_change(self):
        """A download was finished between the run before and the run after: from then on the app used the larger model by itself."""
        self.edit_profile("logis-center", lambda profile: profile.update(models=[{"name": "Large", "original": "a/large", "seen": "[LARGE] opened"}, {"name": "Small", "original": "a/small"}]))
        self.finished()
        self.assertEqual(self.problems("compare"), [])
        with (self.base / "nn2.log").open("a", encoding="utf-8") as log:
            log.write("[LARGE] opened in 65 ms\n")
        self.assertStops(self.problems("compare"), "nn_after: Large answered in only one of the two runs")
        with (self.base / "nn.log").open("a", encoding="utf-8") as log:
            log.write("[LARGE] opened in 70 ms\n")
        self.assertEqual(self.problems("compare"), [])

    def test_a_smaller_precision_on_a_full_card_is_not_the_change(self):
        """While two runs shared the graphics card the app took the smaller weights by itself for a quarter of the answers, in the run after only."""
        self.finished()

        def compared(before, after, **said):
            for name, runs in (("nn.log", before), ("nn2.log", after)):
                text = (self.base / name).read_text(encoding="utf-8").split("\n## run")[0]
                (self.base / name).write_text(text + "".join(f"\n## run_{number}.log\nPRECISION {part}" for number, part in enumerate(runs)), encoding="utf-8")
            return self.problems("compare", **said)

        self.assertStops(compared(["Large: whole 60"], ["Large: whole 62, small 20"]), "nn_after: run_0: Large gave 24% of its answers with small and 0% before")
        self.assertEqual(compared(["Large: whole 60"], ["Large: whole 62, small 20"], nn_after__other_precision="the twenty say the same with both"), [])
        self.assertEqual(compared(["Large: whole 60, small 6"], ["Large: whole 62, small 7"]), [], "that much changes from run to run")
        self.assertEqual(compared(["Large: whole 9"], ["Large: whole 8, small 1"]), [], "and one of nine is no share")
        self.assertStops(compared(["Large: small 9, whole 3"], ["Large: whole 12"]), "Large gave 100% of its answers with whole and 25% before")
        self.assertEqual(compared([], ["Large: small 9"]), [], "nothing is known of a model the other evidence does not name")
        self.edit_profile("logis-center", lambda profile: profile.update(models=[{"name": "Large", "original": "a/large", "seen": "[LARGE] opened"}]))
        for name in ("nn.log", "nn2.log"):
            text = (self.base / name).read_text(encoding="utf-8")
            (self.base / name).write_text("[LARGE] opened\n" + text, encoding="utf-8")
        self.assertStops(compared([], ["Large: small 9"]), "nn: Large answered, and the evidence does not say how precisely; gather it again")
        # Five other worlds that were answered as before do not hide it.
        self.assertStops(compared(["Large: whole 90"] * 5 + ["Large: whole 73"], ["Large: whole 90"] * 5 + ["Large: whole 62, small 20"]), "nn_after: run_5: Large gave 24%")
        # And two in every run are few in each and many in all.
        self.assertStops(compared(["Large: whole 15"] * 6, ["Large: whole 13, small 2"] * 6), "nn_after: all runs together: Large gave 13% of its answers with small and 0% before")
        self.assertEqual(compared(["Large: whole 15"] * 6, ["Large: whole 14, small 1"] * 6), [])

    def test_a_run_that_fills_the_disk_is_not_accepted_whoever_counts_it(self):
        self.finished()
        for name, size, stops in (("nn.log", 12407, False), ("nn2.log", 480, False), ("nn2.log", 12407, True)):
            with (self.base / name).open("a", encoding="utf-8") as log:
                log.write(f"\nLEFT {size} MB in MY_APP_DIR\n")
            self.assertEqual(any("the app left 12407 MB in MY_APP_DIR" in problem for problem in self.problems("compare")), stops, (name, size))

    def test_a_red_test_in_the_evidence_is_work_left_undone(self):
        self.finished("fix")
        self.assertEqual(self.problems("compare"), [])
        with (self.base / "nn2.log").open("a", encoding="utf-8") as log:
            log.write("\ntest utils::dictionary ... FAILED\n")
        self.assertStops(self.problems("compare"), "the test utils::dictionary is red")

    def test_tests_have_to_pass_where_the_project_is_checked_too(self):
        """Three tests took German for known. That is so in a release build, but GitHub builds for debugging, with two languages."""
        self.edit_profile("logis-center", lambda profile: profile.update(tested_also={"with the small dictionary": "TESTED small: 0 failed"}))
        self.finished("fix")
        self.assertStops(self.problems("compare"), "the evidence does not say that the tests pass with the small dictionary")
        with (self.base / "nn2.log").open("a", encoding="utf-8") as log:
            log.write("\nTESTED small: 0 failed\n")
        self.assertEqual(self.problems("compare"), [])

    def test_a_gain_has_to_show_on_cases_not_looked_at(self):
        self.finished()
        self.assertStops(self.problems("compare", dev=self.scores(gain_confirmed=0.0)), "is not a gain")
        self.assertStops(self.problems("compare", dev__confirm=self.card["dev"]["explore"]), "shares cases")

    def test_the_best_of_many_changes_needs_a_clearer_lead(self):
        self.finished()
        self.assertStops(self.problems("compare", dev={key: value for key, value in self.card["dev"].items() if key != "tried"}), "how many changes were measured")
        (self.base / "confirm_new.json").write_text(json.dumps({f"confirm{i}": 0.5 + i / 100 + 0.02 + (0.05 if i % 2 else -0.05) for i in range(12)}), encoding="utf-8")
        self.assertEqual(self.problems("compare", dev__tried=1), [])
        self.assertStops(self.problems("compare", dev__tried=10), "the luckiest of 10 changes")

    def test_pages_of_one_site_are_one_witness_in_development_too(self):
        self.finished()
        # Three of four sites are better, one is worse: twelve cases look like a gain, four sites do not.
        (self.base / "confirm_new.json").write_text(json.dumps({f"confirm{i}": 0.5 + i / 100 + (0.1 if i < 9 else -0.12) for i in range(12)}), encoding="utf-8")
        self.assertEqual(self.problems("compare"), [])
        (self.base / "sites.json").write_text(json.dumps({f"confirm{i}": f"site{i // 3}" for i in range(12)}), encoding="utf-8")
        self.assertStops(self.problems("compare", dev__groups="sites.json"), "is not a gain")
        self.assertStops(self.problems("compare", dev__groups="gone.json"), "must name the group")

    def test_a_fix_needs_a_test_and_may_not_cost_the_benchmark(self):
        self.finished("fix")
        self.card.pop("answers")
        self.assertEqual(self.problems("decide"), [])
        self.assertStops(self.problems("compare", change__tests=[]), "name the tests")
        self.assertStops(self.problems("compare", change__tests=["unknown"]), "not in a changed file")
        self.assertStops(self.problems("compare", nn_after={**self.card["nn_after"], "log": "nn.log2"}), "does not show keeps")
        self.assertStops(self.problems("compare", dev=self.scores(gain_confirmed=-0.1)), "the benchmark got worse")
        self.assertEqual(self.problems("compare", dev={"unaffected": "the benchmark's program does not contain this code"}), [])

    def test_used_cases_stay_used_under_another_name(self):
        used = self.base / "used.jsonl"
        mark_used("wmb", ["a", "b"], "IL-001", used)
        self.assertEqual(used_before("wmb", ["b", "c"], used), {"IL-001": 1})
        self.assertEqual(used_before("other", ["b"], used), {})
        self.assertNotIn('"a"', used.read_text(encoding="utf-8"))

    def test_the_decision_script_refuses_without_a_card(self):
        scores = self.base / "s.json"
        scores.write_text(json.dumps({f"c{i}": 0.5 for i in range(20)}), encoding="utf-8")
        ledger = self.base / "ledger.jsonl"
        run = subprocess.run([sys.executable, str(ROOT / "scripts/run_improvement_loop.py"), "--probe", "p", "--project", "logis-center", "--baseline", str(scores),
                              "--candidate", str(scores), "--change", "x", "--ledger", str(ledger)], capture_output=True, encoding="utf-8")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("--round is needed", run.stderr)
        self.assertFalse(ledger.exists())


if __name__ == "__main__":
    unittest.main()
