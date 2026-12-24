"""The parts of the WebMainBench runner that need no download."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_webmainbench_official as official  # noqa: E402


class Official(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(official.chosen("3-5, 9,20-400", 23), {3, 4, 5, 9, 20, 21, 22})
        self.assertEqual(official.chosen("none", 23), set())

    def test_the_marks_that_give_the_answer_away_are_removed(self):
        page = '<p cc-select="true" class="x mark-selected" data-anno-uid="a-1">text</p>'
        cleaned = official.clean(page)
        for mark in ("cc-select", "mark-selected", "data-anno"):
            self.assertNotIn(mark, cleaned)
        self.assertIn("text", cleaned)

    def test_the_instruction_asks_for_ranges(self):
        text = official.instruction("A📦 输出要求：\nJSON\n🔥 情感激励：B并为每个_item_id返回分类结果")
        self.assertIn("12-40,43", text)
        self.assertNotIn("JSON", text)


if __name__ == "__main__":
    unittest.main()
