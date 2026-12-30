from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchloop import ci  # noqa: E402


def runs(*ends: str) -> list[dict]:
    return [{"status": "completed" if end else "in_progress", "conclusion": end, "createdAt": f"2026-12-{30 - k}T05:00:00Z"} for k, end in enumerate(ends)]


class Ci(unittest.TestCase):
    def test_a_main_branch_that_stays_red_is_said(self):
        self.assertEqual(ci.red_since(runs("", "failure", "cancelled", "failure", "success", "failure")), (2, "2026-12-27"))
        self.assertIsNone(ci.red_since(runs("success", "failure")))
        self.assertIsNone(ci.red_since([]))

    def test_every_project_is_asked_and_silence_is_not_taken_for_green(self):
        def ask(command: list[str]) -> str | None:
            if command[0] == "git":
                return f"https://github.com/Somebody/{command[2]}.git\n"
            return {"Somebody/a": json.dumps(runs("failure", "failure")), "Somebody/b": json.dumps(runs("success"))}.get(command[4])

        said = ci.lines({"one": "a", "two": "b", "three": "c"}, ask)
        self.assertEqual([line.partition(":")[0] for line in said], ["one", "three"])
        self.assertIn("red 2 times", said[0])
        self.assertIn("nobody could be asked", said[1])


if __name__ == "__main__":
    unittest.main()
