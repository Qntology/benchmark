import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import scenario_run  # noqa: E402


class ScenarioRunTests(unittest.TestCase):
    def test_a_scenario_has_no_network_and_no_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "sub" / "run.log"
            asks = ("import os, urllib.request\n"
                    "print('key', os.environ.get('SOME_API_KEY'), 'mine', os.environ['MINE'])\n"
                    "try:\n    urllib.request.urlopen('http://example.com', timeout=20); print('REACHED')\n"
                    "except OSError: print('no way out')\n")
            code = scenario_run.run([sys.executable, "-c", asks], log, env={"SOME_API_KEY": "secret", "MINE": "7"})
            text = log.read_text(encoding="utf-8")
            self.assertEqual(code, 0, text)
            self.assertEqual(text.splitlines()[-2:], ["key None mine 7", "no way out"])
            self.assertIsNone(scenario_run.doubt(text))

    def test_a_run_goes_on_in_the_same_log_and_keeps_the_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "run.log"
            for number, resume in ((3, False), (0, True)):
                self.assertEqual(scenario_run.run([sys.executable, "-c", f"import sys; print('run {number}'); sys.exit({number})"], log, resume=resume), number)
            self.assertEqual(log.read_text(encoding="utf-8").count(scenario_run.HEADER), 2)
            with self.assertRaises(ValueError):
                scenario_run.run(["no-such-program-anywhere"], log)

    def test_a_player_whose_eyes_failed_was_not_measured(self):
        """The app plays on blind and calls itself learned. It says so in one line of its log, and only one of five scripts read it."""
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "run.log"
            for line, code in (("[ISLAND EYES] shape mismatch", 1), ("saw [ISLAND EYES] in a book", 0)):
                self.assertEqual(scenario_run.run([sys.executable, "-c", f"import sys; print({line!r}, file=sys.stderr)"], log), code, line)
                self.assertEqual("STOP: a sense failed" in log.read_text(encoding="utf-8"), bool(code))

    def test_an_app_does_not_answer_from_an_earlier_run(self):
        with tempfile.TemporaryDirectory() as folder:
            place, log = Path(folder) / "app", Path(folder) / "run.log"
            (place / "db").mkdir(parents=True)
            command = [sys.executable, "-c", "print('ran')"]
            self.assertEqual(scenario_run.run(command, log, env={"MY_APP_DIR": str(place)}), 0, "empty folders are no memory")
            (place / "db" / "pages.db").write_text("the rows are tabs", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "earlier run"):
                scenario_run.run(command, log, env={"MY_APP_DIR": str(place)})
            self.assertEqual(scenario_run.run(command, log, env={"MY_APP_DIR": str(place)}, resume=True), 0)
            self.assertEqual(scenario_run.run(command, log, env={"PICTURES": str(place)}), 0)

    def test_what_an_app_leaves_on_the_disk_is_seen(self):
        """220 MB of calculations stayed for every paper until the app was closed, and it was the full disk that said so."""
        with tempfile.TemporaryDirectory() as folder:
            place, log = Path(folder) / "app", Path(folder) / "run.log"
            place.mkdir()
            command = [sys.executable, "-c", f"open(r'{place / 'cache.bin'}', 'wb').write(bytes(3_100_000)); print('ran')"]
            self.assertEqual(scenario_run.run(command, log, env={"MY_APP_DIR": str(place), "PICTURES": folder}), 0)
            text = log.read_text(encoding="utf-8")
            self.assertEqual(scenario_run.LEFT.findall(text), [("3", "MY_APP_DIR")])
            self.assertIsNone(scenario_run.doubt(text))
            self.assertIn("does not clean up", scenario_run.doubt(text.replace("LEFT 3 MB", "LEFT 12337 MB")))

    def test_a_program_without_the_latest_change_does_not_answer(self):
        with tempfile.TemporaryDirectory() as folder:
            repo, program = Path(folder) / "repo", Path(folder) / "app.exe"
            (repo / "src").mkdir(parents=True)
            source = repo / "src" / "lib.rs"
            source.write_text("fn old() {}", encoding="utf-8")
            for command in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "start"]):
                subprocess.run(["git", "-C", str(repo), *command], check=True, capture_output=True)
            program.write_bytes(b"built")
            os.utime(program, (1000, 1000))
            self.assertEqual(scenario_run.changed_since(program, repo), ["src/lib.rs"], "a merged change is not in an old program either")
            os.utime(source, (500, 500))
            self.assertEqual(scenario_run.changed_since(program, repo), [], "built after the last change")
            source.write_text("fn new() {}", encoding="utf-8")
            (repo / "src" / "more.rs").write_text("", encoding="utf-8")
            (repo / "notes.md").write_text("", encoding="utf-8")
            self.assertEqual(scenario_run.changed_since(program, repo), ["src/lib.rs", "src/more.rs"])
            with self.assertRaisesRegex(ValueError, "older than src/lib.rs"):
                scenario_run.run([sys.executable, "-c", "pass"], Path(folder) / "run.log", repo=self.aged(repo))
            # A script that asks the program is no older than anything; it is the program that has to hold the change.
            log, ask = Path(folder) / "asked.log", [sys.executable, "-c", "pass", str(program)]
            os.utime(source, None)
            with self.assertRaisesRegex(ValueError, "app.exe is older than src/"):
                scenario_run.run(ask, log, repo=repo, answers=str(program))
            with self.assertRaisesRegex(ValueError, "is not what this command asks"):
                scenario_run.run(ask[:3], log, repo=repo, answers=str(program))
            os.utime(program, None)
            self.assertEqual(scenario_run.changed_since(program, repo), [])
            self.assertEqual(scenario_run.run(ask, log, repo=repo, answers=str(program)), 0)
            said = log.read_text(encoding="utf-8")
            self.assertIn(scenario_run.sha256(program)[:12], said.splitlines()[0])
            self.assertRegex(said, r"(?m)^VERSION repo [0-9a-f]{40} with 2 changed files$")
            for place in ("https://github.com/Somebody/logis-center.git", "git@github.com:Somebody/logis-center", r"C:\\code\\logis-center"):
                subprocess.run(["git", "-C", str(repo), "config", "remote.origin.url", place], check=True)
                self.assertRegex(scenario_run.version(repo), r"^VERSION logis-center [0-9a-f]{40} ", "a second checkout in a folder of another name")

    @unittest.skipUnless(os.name == "nt", "the paths inside a program begin with a drive only here")
    def test_a_program_built_with_a_folder_of_this_machine_says_so(self):
        """Local folders had taken the place of the versions the project names, and the evidence did not say a word about them."""
        with tempfile.TemporaryDirectory() as folder:
            top = Path(folder).resolve()
            (top / "projects").mkdir()
            source = {name: top / name / "crates" / "a-crate" / "src" / "lib.rs" for name in ("logis-center", "louis-vision")}
            for name, file in source.items():
                (top / "projects" / f"{name}.json").write_text("{}", encoding="utf-8")
                file.parent.mkdir(parents=True)
                file.write_text("fn old() {}", encoding="utf-8")
                for command in (["init", "-q"], ["config", "remote.origin.url", f"https://github.com/Somebody/{name}.git"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "start"]):
                    subprocess.run(["git", "-C", str(top / name), *command], check=True, capture_output=True)
            program, fetched = top / "app.exe", "C:\\Users\\a\\.cargo\\git\\checkouts\\premium-discount-1f\\8cd8745\\crates\\b\\src\\lib.rs"
            program.write_bytes(f"\0{fetched}\0{source['louis-vision']}\0crates\\own\\src\\lib.rs\0".encode())
            built = lambda: scenario_run.built_from(program, top / "logis-center", top / "projects")  # noqa: E731
            self.assertEqual(built(), [scenario_run.version(top / "louis-vision")])
            source["louis-vision"].write_text("fn new() {}", encoding="utf-8")
            self.assertRegex(built()[0], r" with 1 changed files$", "nobody could build that again")
            program.write_bytes(fetched.encode())
            self.assertEqual(built(), [], "what cargo fetched is what the manifest names")

    def test_the_profile_fixes_what_the_app_would_choose_by_the_free_memory(self):
        with tempfile.TemporaryDirectory() as folder:
            repo, profiles, log = Path(folder) / "repo", Path(folder) / "projects", Path(folder) / "run.log"
            (repo / "src").mkdir(parents=True)
            profiles.mkdir()
            (repo / "notes.md").write_text("", encoding="utf-8")
            for command in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "start"]):
                subprocess.run(["git", "-C", str(repo), *command], check=True, capture_output=True)
            self.assertEqual(scenario_run.steady(repo, profiles), {}, "a project without a profile")
            (profiles / "repo.json").write_text('{"steady": {"MY_PRECISION": "q8", "MY_CACHE": "whole"}}', encoding="utf-8")
            self.assertEqual(scenario_run.steady(repo, profiles), {"MY_PRECISION": "q8", "MY_CACHE": "whole"})
            tell = [sys.executable, "-c", "import os; print(os.environ.get('MY_PRECISION'), os.environ.get('MY_CACHE'))"]
            with mock.patch.object(scenario_run, "PROFILES", profiles):
                scenario_run.run(tell, log, repo=repo)
                self.assertIn("STEADY MY_PRECISION=q8 MY_CACHE=whole\nq8 whole\n", log.read_text(encoding="utf-8"))
                scenario_run.run(tell, log, repo=repo, env={"MY_PRECISION": "q4"})
                self.assertIn("STEADY MY_CACHE=whole\nq4 whole\n", log.read_text(encoding="utf-8"), "what a run sets itself counts")
                scenario_run.run(tell, log)
                self.assertNotIn("STEADY", log.read_text(encoding="utf-8"))

    def aged(self, repo):
        """The interpreter stands for the program here, so the change has to be younger than it."""
        later = Path(sys.executable).stat().st_mtime + 5
        for file in repo.glob("src/*.rs"):
            os.utime(file, (later, later))
        return repo

    def test_a_copy_of_an_old_program_is_as_old_as_the_program(self):
        with tempfile.TemporaryDirectory() as folder:
            program, now = Path(folder) / "app.exe", 1_800_000_000
            def lies_there(linked):
                program.write_bytes(b"MZ" + b"\0" * 58 + (128).to_bytes(4, "little") + b"\0" * 64 + b"PE\0\0" + b"\0" * 4 + linked.to_bytes(4, "little") + b"\0" * 200)
                os.utime(program, (now, now))
                return scenario_run.built_at(program)
            self.assertEqual(lies_there(now - 25_000), now - 25_000, "copied today, linked seven hours ago")
            for no_date in (0, now + 9_000, 7):
                self.assertEqual(lies_there(no_date), now)
            program.write_text("#!/bin/sh")
            os.utime(program, (now, now))
            self.assertEqual(scenario_run.built_at(program), now)

    def test_a_model_that_was_fetched_meanwhile_spoils_the_run(self):
        started = f"{scenario_run.HEADER} 2026-12-24 21:36:00 abc app.exe\n"
        self.assertIsNone(scenario_run.doubt(started + "Loading embeddinggemma-2\ndownload failed: error sending request\n"))
        self.assertIn("1.08GB", scenario_run.doubt(started + "ok\nQwen3.5-4B 27% (1.08GB / 3.99GB) · 3.0MB/s · 16 min left\nok\n"))
        self.assertIn("run_offline", scenario_run.doubt("Loading embeddinggemma-2\n"))


if __name__ == "__main__":
    unittest.main()
