import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from loop_world import LoopWorld  # noqa: E402

from benchloop import project_profile  # noqa: E402
from benchloop.product_code import Products  # noqa: E402


class ProductCode(LoopWorld):
    def way(self, project, code):
        return Products(self.world().profiles).way_in(project, code)

    def write(self, project, path, text):
        (self.repos[project] / path).write_text(text, encoding="utf-8")

    def test_the_way_in_is_found_backwards(self):
        self.assertEqual(self.way("premium-discount", "crates/pd-judge/src/lib.rs::fn gain"),
                         ["logis-center:apps/desktop/src/lib.rs::run", "louis-vision:crates/lv-see/src/lib.rs::find", "premium-discount:crates/pd-judge/src/lib.rs::gain"])
        # Called, but only by a function that nobody calls.
        self.assertEqual(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn inner"), [])

    def test_the_code_can_be_read_as_it_was_in_a_commit(self):
        body = "crates/lc-read/src/lonely.rs::fn body"
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::lonely::body();\n}\n")
        self.assertTrue(self.way("logis-center", body))
        before = Products(self.world().profiles, {"logis-center": "HEAD"})
        self.assertEqual(before.way_in("logis-center", body), [])
        self.assertEqual(before.way_in("logis-center", "crates/lc-read/src/lib.rs::fn split")[0], "logis-center:apps/desktop/src/lib.rs::run")

    def test_measuring_programs_inside_the_product_do_not_count(self):
        self.assertEqual(self.way("louis-vision", "crates/lv-see/src/lib.rs::fn rank"), [])
        self.edit_profile("louis-vision", lambda profile: profile.pop("side_code"))
        self.assertTrue(self.way("louis-vision", "crates/lv-see/src/lib.rs::fn rank"))

    def test_tests_comments_and_imports_are_no_use(self):
        self.assertEqual(self.way("premium-discount", "crates/pd-judge/src/lib.rs::fn slices"), [])
        app = "apps/desktop/src/lib.rs"
        for text in ("use lc_read::lonely::body;\npub fn run() {}\n", "pub fn run() {\n    // lc_read::lonely::body();\n}\n",
                     "pub fn run() {}\n#[cfg(test)]\nmod tests {\n    fn t() {\n        lc_read::lonely::body();\n    }\n}\n"):
            self.write("logis-center", app, text)
            self.assertEqual(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn body"), [], text)
        self.write("logis-center", app, "pub fn run() {\n    lc_read::lonely::body();\n}\n")
        self.assertTrue(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn body"))

    def test_a_function_of_the_same_name_in_another_module_is_no_way_in(self):
        """logis-center called its own value_grounding::verify, and the verify of louis-vision's grounding was said to be reached."""
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub mod lonely;\npub mod very_lonely;\n\npub fn read() {}\n\npub fn split() {}\n")
        self.write("logis-center", "crates/lc-read/src/very_lonely.rs", "pub fn body() {}\n")
        use = "use lc_read::lonely;\npub fn run() {{\n    lc_read::{}::body();\n}}\n"
        self.write("logis-center", "apps/desktop/src/lib.rs", use.format("very_lonely"))
        self.assertEqual(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn body"), [])
        self.assertTrue(self.way("logis-center", "crates/lc-read/src/very_lonely.rs::fn body"))
        self.write("logis-center", "apps/desktop/src/lib.rs", use.format("lonely"))
        self.assertTrue(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn body"))

    def test_a_caller_that_knows_only_the_trait_is_a_way_in_once_somebody_makes_the_type(self):
        """The player of the battleground calls dyn Senses; its learned eyes were said to be reached by no app."""
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub mod lonely;\n\npub fn read() {}\n\npub fn split() {}\n\npub trait Sense {\n    fn look_well(&self);\n}\n")
        self.write("logis-center", "crates/lc-read/src/lonely.rs", "pub struct Learned;\n\nimpl crate::Sense for Learned {}\n\nimpl Sense for Learned {\n    fn look_well(&self) {\n        body();\n    }\n}\n\nfn body() {}\n")
        play = "fn play(eyes: &dyn Sense) {\n    eyes.look_well();\n}\n\n"
        body = "crates/lc-read/src/lonely.rs::fn body"
        self.write("logis-center", "apps/desktop/src/lib.rs", "use prelude::Sense;\n\n" + play + "pub fn run(eyes: &dyn Sense) {\n    play(eyes);\n}\n")
        self.assertEqual(self.way("logis-center", body), [], "nobody makes the type, so nobody looks through it")
        self.write("logis-center", "apps/desktop/src/other.rs", "use lc_read::lonely::Learned;\n\npub fn open() -> Learned {\n    Learned\n}\n")
        self.assertTrue(self.way("logis-center", body))
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub mod lonely;\n\npub fn read() {}\n\npub fn split() {}\n\npub trait Sense {\n    fn other(&self);\n}\n")
        self.assertEqual(self.way("logis-center", body), [], "the trait does not have this name")

    def test_what_names_cannot_tell_is_said_in_the_profile(self):
        """``flush`` is a method of many things. Who has read the code says so, and says where."""
        self.assertTrue(self.world().ways("logis-center.pages")["read"])
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"][0].update(no_app=""))
        self.assertTrue([text for text in project_profile.problems(self.world().profiles, {"wmb": {}}) if "say in no_app where you looked" in text])
        self.edit_profile("logis-center", lambda profile: profile["axes"]["pages"]["flow"][0].update(no_app="run calls the read of the window, seen in lib.rs"))
        self.assertEqual(self.world().ways("logis-center.pages")["read"], [])

    def test_another_way_of_the_app_may_still_go_through_old_code(self):
        """Documents on the screens were read by louis-vision, trade papers by the old reader. The stage was reached, so nobody looked."""
        stage = {"stage": "read", "code": "crates/lc-read/src/lib.rs::fn read", "old_code": ["crates/lc-read/src/lonely.rs::fn body"]}
        ways = lambda: Products(self.world().profiles).old_ways("logis-center", stage)  # noqa: E731
        self.assertEqual(ways(), [], "only a measuring program calls it")
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::read();\n    papers();\n}\n\nfn papers() {\n    lc_read::lonely::body();\n}\n")
        self.assertEqual(ways(), ["logis-center:apps/desktop/src/lib.rs::papers still calls body"])
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::read();\n}\n")
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub mod lonely;\n\npub fn read() {\n    lonely::body();\n}\n\npub fn split() {}\n")
        self.assertEqual(ways(), [], "the new code may fall back on the old")
        stage["old_code"] = ["crates/lc-read/src/gone.rs::fn vanished"]
        self.assertEqual(ways(), [], "old code that was deleted is no way, and no reason to stop")
        stage["old_code"] = ["crates/lc-read/src/lonely_before.rs::fn body"]
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::read();\n    papers();\n}\n\nfn papers() {\n    lc_read::lonely::body();\n}\n")
        self.assertEqual(ways(), ["logis-center:apps/desktop/src/lib.rs::papers still calls body"], "the file moved, and the app goes there as before")

    def test_the_same_name_elsewhere_is_not_a_use(self):
        body = "crates/lc-read/src/lonely.rs::fn body"
        for text in ("pub fn run() {\n    lc_read::read();\n    response.body();\n}\n",  # a method of something else
                     "pub fn run() {\n    lc_read::read();\n    let body = 1;\n    show(body);\n}\n"):  # a variable
            self.write("logis-center", "apps/desktop/src/lib.rs", text)
            self.assertEqual(self.way("logis-center", body), [], text)
        # A private function is only called from its own file, and a crate only from one that depends on it.
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::lonely::inner();\n}\n")
        self.assertEqual(self.way("logis-center", "crates/lc-read/src/lonely.rs::fn inner"), [])
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    lc_read::lonely::body();\n}\n")
        self.write("logis-center", "apps/desktop/Cargo.toml", '[package]\nname = "desktop"\n')
        self.assertEqual(self.way("logis-center", body), [])

    def test_a_call_after_an_inner_function_belongs_to_the_outer_one(self):
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    fn helper() {\n        1;\n    }\n    lc_read::split();\n}\n")
        self.assertEqual(self.way("logis-center", "crates/lc-read/src/lib.rs::fn split")[0], "logis-center:apps/desktop/src/lib.rs::run")

    def test_a_name_that_is_passed_on_is_still_the_same_code(self):
        gain = "crates/pd-judge/src/lib.rs::fn gain"
        self.write("louis-vision", "crates/lv-see/src/lib.rs", "pub fn find() {}\npub fn rank() {}\n")
        self.assertEqual(self.way("premium-discount", gain), [], "nobody calls it any more")
        # lc-read gets it from pd-judge and passes it on; the app knows only lc-read.
        self.write("logis-center", "crates/lc-read/Cargo.toml", '[package]\nname = "lc-read"\n[dependencies]\npd-judge = "1"\n')
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub mod lonely;\npub use pd_judge::{gain, slices};\npub fn read() {}\npub fn split() {}\n")
        self.write("logis-center", "apps/desktop/src/lib.rs", "use lc_read::{gain, read};\npub fn run() {\n    read();\n    gain();\n}\n")
        self.assertEqual(self.way("premium-discount", gain), ["logis-center:apps/desktop/src/lib.rs::run", "premium-discount:crates/pd-judge/src/lib.rs::gain"])
        self.assertEqual(self.way("premium-discount", "crates/pd-judge/src/lib.rs::fn slices"), [], "passing on is no use")

    def test_who_gets_to_a_piece_of_code(self):
        products, judge = Products(self.world().profiles), "crates/pd-judge/src/lib.rs::fn "
        self.assertEqual([products.gets_to(project, "premium-discount", judge + "gain") for project in ("louis-vision", "logis-center")], [True, True])
        self.assertFalse(products.gets_to("louis-vision", "premium-discount", judge + "slices"), "only a test calls it")
        self.assertEqual(products.leads_to("logis-center", "crates/lc-read/src/lonely.rs::fn inner"), {"inner", "body"}, "two doors of one library to the same heart")

    def test_the_same_work_done_twice_is_found_by_its_name(self):
        """logis-center had a copy of the shared double centring. The library was repaired, its stage counted as reached, and the app went on with the copy."""
        self.write("premium-discount", "crates/pd-judge/src/lib.rs", "pub fn centre_table(x: f64) -> bool {\n    x > 0.0\n}\n")
        shared = "crates/pd-judge/src/lib.rs::pub fn centre_table"
        app = "pub fn run() {{\n    lc_read::read();\n    centre_table_here();\n}}\n\nfn centre_table_here() {{\n    {}\n}}\n"
        for body, found in (("own_sum();", ["logis-center:apps/desktop/src/lib.rs::centre_table_here"]), ("pd_judge::centre_table(1.0);", [])):
            self.write("logis-center", "apps/desktop/src/lib.rs", app.format(body))
            self.assertEqual(Products(self.world().profiles).copies("premium-discount", shared), found, body)
        self.write("logis-center", "apps/desktop/src/lib.rs", "pub fn run() {\n    centre_table();\n}\n\npub fn centre_table() {\n    pd_judge::centre_table(1.0);\n}\n")
        self.assertEqual(Products(self.world().profiles).copies("logis-center", "apps/desktop/src/lib.rs::pub fn centre_table"), [], "a door to the shared one is no copy of it")

    def test_a_marked_place_belongs_to_the_function_around_it(self):
        self.write("logis-center", "crates/lc-read/src/lib.rs", "pub fn read() {\n    // [NOISE FILTER]\n}\n\npub fn split() {}\n")
        self.assertEqual(self.way("logis-center", "crates/lc-read/src/lib.rs::[NOISE FILTER]")[-1], "logis-center:crates/lc-read/src/lib.rs::read")


if __name__ == "__main__":
    unittest.main()
