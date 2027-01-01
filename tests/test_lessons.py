import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import lessons  # noqa: E402


class Lessons(unittest.TestCase):
    def lesson(self, folder, people):
        """A grey picture with somebody, light above and dark below, at 200, 300."""
        picture = bytearray([90]) * (lessons.WIDE * lessons.HIGH * 3)
        for row in range(300 - lessons.SKY - 20, 300 - lessons.SKY + 20):
            at = (row * lessons.WIDE + 190) * 3
            picture[at:at + 60] = bytes([180 if row < 300 - lessons.SKY else 20]) * 60
        name = Path(folder) / "train_stream"
        name.with_suffix(".rgb").write_bytes(bytes(picture) * 4)
        name.with_suffix(".jsonl").write_text("\n".join(json.dumps({"people": people}) for _ in range(4)), encoding="utf-8")
        return name

    def test_people_where_the_picture_shows_nothing_are_no_lesson(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lessons.unfit([self.lesson(folder, [[200, 300, 10]])]), [])
            wrong = self.lesson(folder, [[200, 300, 10], [800, 300, 10]])
            self.assertEqual(lessons.nobody_there(wrong), (4, 8))
            self.assertEqual(len(lessons.unfit([wrong])), 1)


if __name__ == "__main__":
    unittest.main()
