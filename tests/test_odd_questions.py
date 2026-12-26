import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import odd_questions  # noqa: E402


def log(*answers):
    """What the app writes for each question: the periods it read, the days it looks in, and the kinds of record."""
    out = []
    for name, periods, kinds in answers:
        out.append(f"@@EVAL BEGIN {name} (1/40) search")
        for start, end, operator, used in periods:
            out += [f"  📅 [EXACT PERIOD] {start} ~ {end} | op={operator} | 단위=month", f"   ⏳ [DETERMINISTIC TIME GUIDE] Exact period {start} ~ {end} (op={operator}, 연도명시=false) → {used[0]} ~ {used[1]} (오늘 2026-12-11)"]
        out.append(f"[AI-SEARCH] 🧩 [WHOLE QUERY FUSION/x] 유형 {json.dumps(kinds)}")
    return "\n".join(out)


class OddQuestionTests(unittest.TestCase):
    """"Orders except in June" showed those of June only. The templates of the search world leave no month out, so every count was the same."""

    def at(self, question):
        return next(at for at, row in enumerate(odd_questions.QUESTIONS) if row[1] == question)

    def judge(self, question, periods, kinds=("order", "goods", "review", "tracking")):
        found = odd_questions.judge(log((odd_questions.name(self.at(question)), periods, list(kinds))))
        return found[f"{question}: time"], found.get(f"{question}: kinds")

    def test_a_question_is_read_for_what_it_says(self):
        june = ("2026-06-01", "2026-06-30", "between", ("2026-06-01", "2026-06-30"))
        self.assertEqual(self.judge("all orders except in June", []), (True, True))
        self.assertEqual(self.judge("all orders except in June", [june]), (False, True), "the opposite of what was asked for")
        self.assertEqual(self.judge("orders in June 2026 up to 50 euros", [june]), (True, True))
        self.assertEqual(self.judge("orders in June 2026 up to 50 euros", [june[:2] + ("lte", june[3])]), (False, True), "until June is more than June")
        self.assertEqual(self.judge("orders in June and July", [june]), (False, True), "one of the two months is lost")
        self.assertEqual(self.judge("Welche Kopfhörer haben die besten Bewertungen?", [], ["review"]), (True, False), "the goods are lost")

    def test_the_year_is_the_one_the_app_looks_in(self):
        """ "Until 31 December" was moved back a year, and every order of this year was gone. The days read were right; the year came after them."""
        day = ("2026-12-31", "2026-12-31", "lte")
        self.assertEqual(self.judge("orders to ship before December 31", [(*day, ("2026-12-31", "2026-12-31"))]), (True, True))
        self.assertEqual(self.judge("orders to ship before December 31", [(*day, ("2025-12-31", "2025-12-31"))]), (False, True))

    def test_a_question_nobody_asked_is_wrong(self):
        self.assertFalse(any(odd_questions.judge("").values()))

    def test_every_question_has_a_name_of_its_own_and_is_in_the_plan(self):
        with tempfile.TemporaryDirectory() as room:
            odd_questions.plan(file := Path(room) / "plan.jsonl")
            rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["query"] for row in rows], [question for _, question, _, _ in odd_questions.QUESTIONS])
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertLessEqual({lang for lang, *_ in odd_questions.QUESTIONS}, set("en de es fr ja pt ar cs it ko nl zh".split()))


if __name__ == "__main__":
    unittest.main()
