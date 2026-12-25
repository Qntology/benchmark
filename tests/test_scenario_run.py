import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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

    def aged(self, repo):
        """The interpreter stands for the program here, so the change has to be younger than it."""
        later = Path(sys.executable).stat().st_mtime + 5
        for file in repo.glob("src/*.rs"):
            os.utime(file, (later, later))
        return repo

    def test_a_model_that_was_fetched_meanwhile_spoils_the_run(self):
        started = f"{scenario_run.HEADER} 2026-12-24 21:36:00 abc app.exe\n"
        self.assertIsNone(scenario_run.doubt(started + "Loading embeddinggemma-2\ndownload failed: error sending request\n"))
        self.assertIn("1.08GB", scenario_run.doubt(started + "ok\nQwen3.5-4B 27% (1.08GB / 3.99GB) · 3.0MB/s · 16 min left\nok\n"))
        self.assertIn("run_offline", scenario_run.doubt("Loading embeddinggemma-2\n"))


if __name__ == "__main__":
    unittest.main()
