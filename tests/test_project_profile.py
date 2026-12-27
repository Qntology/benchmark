import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import ROOT, LoopWorld

from benchloop import project_profile  # noqa: E402


class ProjectProfile(LoopWorld):
    def problems(self, project, change):
        self.edit_profile(project, change)
        world = self.world()
        return "\n".join(project_profile.problems(world.profiles, world.benchmarks))

    def test_a_true_profile_has_no_problems(self):
        self.assertEqual(self.problems("logis-center", lambda profile: None), "")

    def test_ready_made_gguf_is_not_an_original(self):
        for original in ("Qwen/Qwen3-0.6B-GGUF", ""):
            self.assertIn("the projects convert them", self.problems("logis-center", lambda profile: profile.update(models=[{"name": "Qwen3", "original": original}])))
        self.assertEqual(self.problems("logis-center", lambda profile: profile.update(models=[{"name": "Qwen3", "original": "Qwen/Qwen3-0.6B"}])), "")

    def test_code_that_moved_is_noticed(self):
        (self.repos["logis-center"] / "crates/lc-read/src/lib.rs").write_text("pub fn read() {}\n", encoding="utf-8")
        self.assertIn("fn split does not occur", self.problems("logis-center", lambda profile: None))

    def test_a_stage_is_never_benchmark_code(self):
        def change(profile):
            profile["axes"]["pages"]["flow"][1]["code"] = "apps/bench-adapter/src/main.rs::fn main"
        self.assertIn("not a stage of the product", self.problems("logis-center", change))

    def test_an_axis_may_be_a_program_that_measures(self):
        """All that the evaluator consists of is no part of the product for the profile, so no change of it could ever be taken over, and `next` asked for one."""
        flow = [{"stage": "look", "code": "crates/lv-see/src/lib.rs::fn rank", "does": "d"}, {"stage": "find", "code": "crates/lv-see/src/eval_nn.rs::pub fn measure", "does": "d"}]
        said = self.problems("louis-vision", lambda profile: profile["axes"]["find"].update(flow=flow))
        self.assertIn("find: its code is said to be no part of the product", said)
        self.assertEqual(self.world().ways("louis-vision.find")["look"], [], "only programs that measure get there")
        self.assertEqual(self.problems("louis-vision", lambda profile: profile["axes"]["find"].update(program="crates/lv-see/src/")), "")
        self.assertTrue(self.world().ways("louis-vision.find")["look"], "what the program of the axis gets to is reached")

    def test_a_recorded_level_says_when_it_was_measured(self):
        def learned(line):
            return lambda profile: profile["axes"]["pages"].update(learned=[line])
        self.assertIn("say on which day this was measured", self.problems("logis-center", learned("저장소 기록: MRR 0.961")))
        self.assertEqual(self.problems("logis-center", learned("저장소 기록(2026-11-12): MRR 0.961")), "")

    def test_an_axis_stands_on_axes_that_exist(self):
        self.assertIn("logis-center.gone is not an axis", self.problems("premium-discount", lambda profile: profile["axes"]["judge"].update(relies_on=["logis-center.gone"])))

    def test_every_axis_says_what_each_layer_can_do(self):
        self.assertIn("levers", self.problems("louis-vision", lambda profile: profile["axes"]["find"]["levers"].pop("sds")))

    def test_old_code_that_is_gone_is_said_to_be(self):
        """Its file had moved. The app went there as before, and nobody was told that the profile no longer knew where."""
        for old, stops in (("crates/lc-read/src/lonely.rs::fn body", False), ("crates/lc-read/src/moved.rs::fn body", True)):
            said = self.problems("logis-center", lambda profile, old=old: profile["axes"]["pages"]["flow"][0].update(old_code=[old]))
            self.assertEqual("is not there any more; take it out of old_code" in said, stops, said)

    def test_the_real_profiles_name_the_three_projects_and_their_own_axes(self):
        for project in project_profile.PROJECTS:
            profile = json.loads((ROOT / "projects" / f"{project}.json").read_text(encoding="utf-8"))
            self.assertEqual(profile["project"], project)
            for name, axis in profile["axes"].items():
                self.assertTrue(axis["only_here"] and axis["scenario"]["harder"] and project_profile.layers(axis), f"{project}.{name}")


if __name__ == "__main__":
    unittest.main()
