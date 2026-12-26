import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("count_search", ROOT / "scripts" / "count_search.py")
count_search = importlib.util.module_from_spec(spec)
spec.loader.exec_module(count_search)


class CountSearchTests(unittest.TestCase):
    def test_an_answer_to_an_unknown_question_is_not_left_out_in_silence(self):
        """Of 28 answered questions about the papers of two other shops 22 were neither right nor wrong."""
        known = {"C1-copper-en": {}, "R2-copper-en": {}}
        answers = [{"id": "keys", "kind": "keys"}, {"id": "dump", "kind": "dump"}, {"id": "C1-copper-en", "kind": "search"}, {"id": "X2-copper-en", "kind": "search"}, {"id": "R2-sorae-ko", "kind": "search"}, {"id": "X9-sorae-ko"}]
        self.assertEqual(count_search.unknown(answers, known), ["R2-sorae-ko", "X9-sorae-ko"], "X is a trade question R that was asked in the shop")
        self.assertEqual(count_search.unknown(answers[:4], known), [])


if __name__ == "__main__":
    unittest.main()
