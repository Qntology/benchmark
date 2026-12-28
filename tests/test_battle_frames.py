import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(json.loads((ROOT / "projects" / "louis-vision.json").read_text(encoding="utf-8"))["repo"])
RULES = REPO / "apps/vision/crates/sandbox-game/src/battleground/real.rs"


class BattleFrameTests(unittest.TestCase):
    def test_the_zone_of_the_island_is_the_one_that_was_read_off_a_match(self):
        """A rule that was only assumed stood in the island for two days, two to four times off. What was measured is held against the code."""
        if not RULES.is_file() or "ZONES" not in RULES.read_text(encoding="utf-8"):
            self.skipTest("louis-vision with the official-like rules is not on this machine")
        rows = re.findall(r"^\| (\d) \| (\d+)[^|]*\| (\d+) \| ([\d.]+) \|", (ROOT / "docs" / "battleground_frames.md").read_text(encoding="utf-8"), re.MULTILINE)
        said = [(int(wait) + (90 if phase == "1" else 0), int(shrink), float(part)) for phase, wait, shrink, part in rows]
        body = re.search(r"ZONES: [^=]*= \[(.*?)\];", RULES.read_text(encoding="utf-8"), re.DOTALL)[1]
        code = [(int(a), int(b), float(c)) for a, b, c in re.findall(r"\((\d+), (\d+), ([\d.]+)\)", body)]
        self.assertEqual(len(said), 9)
        self.assertEqual(said, code)


if __name__ == "__main__":
    unittest.main()
