import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import search_world  # noqa: E402

LOG = """@@EVAL BEGIN q1 (1/3) search
[AI-SEARCH] x [WHOLE QUERY FUSION/commerce] 유형 ["order", "tracking"] | 해석 2 · 벡터 5
@@EVAL BEGIN q2 (2/3) search
[AI-SEARCH] x [WHOLE QUERY FUSION/shipping] 유형 ["CI"] | 해석 1
@@EVAL BEGIN q3 (3/3) search
nothing was understood
"""


class SearchWorldTests(unittest.TestCase):
    def test_a_question_goes_a_way_and_the_app_says_what_it_is_about(self):
        self.assertEqual([search_world.on_the_way(kind) for kind in ("order→tracking", "PO→BL×2", "goods+month→order", "event period→order", "goods")],
                         [{"order", "tracking"}, {"po", "bl"}, {"goods", "month", "order"}, {"event", "period", "order"}, {"goods"}])
        self.assertEqual({name: search_world.understood(log) for name, log in search_world.by_question(LOG).items()}, {"q1": ["order", "tracking"], "q2": ["CI"], "q3": []})

    def test_every_stage_is_counted_for_what_it_can_lose(self):
        rows = [{"id": "q1", "kind": "order→tracking", "rall": 0.5, "hit1": 1.0, "domain": "commerce"}, {"id": "q2", "kind": "PO→BL×2", "rall": 1.0, "hit1": 0.0, "domain": "shipping"},
                {"id": "q3", "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": "commerce"}]
        relevant = {"q1": ["a", "b"], "q2": ["c", "d"], "q3": ["e"]}
        found = search_world.judge(rows, relevant, search_world.by_question(LOG))
        self.assertEqual(found, {"어디서 찾기": (2, 2), "질의 나누기": (1, 2), "후보 모으기": (3, 5), "순위 합치기": (1, 3), "건너가기": (3, 4)}, "every question counts for the ranking, also one that never got there; a question without a link has no way to go")

    def test_the_month_a_question_names_has_to_be_read(self):
        """With the real analyser no month was read at all. The simpler way that stood in for it had read half of them, and only the order of the answers was counted."""
        rows = [{"id": name, "kind": "customer→tracking", "rall": 1.0, "hit1": 1.0, "domain": "commerce"} for name in ("june", "a week", "none", "no month")]
        kinds = '[WHOLE QUERY FUSION/commerce] 유형 ["tracking"]'
        logs = {"june": f"{kinds} [EXACT PERIOD] 2026-06-01 ~ 2026-06-30 | op=between", "a week": f"{kinds} [EXACT PERIOD] 2026-06-01 ~ 2026-06-07 | op=between", "none": kinds, "no month": kinds}
        months, relevant = {"june": 6, "a week": 6, "none": 6}, dict.fromkeys(logs, ["a"])
        self.assertEqual(search_world.judge(rows, relevant, logs, months)["질의 나누기"], (5, 7))
        self.assertEqual(search_world.failed(rows, relevant, logs, months)["질의 나누기"], ["a week: month", "none: month"])
        self.assertEqual(search_world.judge(rows[:1], relevant, logs, {"june": 7})["질의 나누기"], (1, 2))

    def test_the_failed_questions_are_known_by_name(self):
        rows = [{"id": "q1", "kind": "order→tracking", "rall": 0.25, "hit1": 1.0, "domain": "commerce"}, {"id": "q3", "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": "commerce"}]
        relevant = {"q1": ["a", "b", "c", "d"], "q3": ["e"]}
        found, names = search_world.judge(rows, relevant, search_world.by_question(LOG)), search_world.failed(rows, relevant, search_world.by_question(LOG))
        self.assertEqual({stage: total - right for stage, (right, total) in found.items()}, {stage: len(failed) for stage, failed in names.items()})
        self.assertEqual((names["후보 모으기"], names["순위 합치기"], names["어디서 찾기"]), (["q1 #1", "q1 #2", "q1 #3", "q3"], ["q3"], []))

    def test_a_question_that_fails_once_less_has_no_new_failure(self):
        """It was named by how many of its checks failed: "x #1" and "x #2" before, "x" afterwards, and the harness took the better run for a worse one."""
        row = {"id": "x", "kind": "goods+month→order", "rall": 0.0, "hit1": 0.0, "domain": "commerce"}
        relevant, months = {"x": ["a", "b"]}, {"x": 4}
        before = search_world.failed([row], relevant, {"x": '[WHOLE QUERY FUSION/commerce] 유형 ["event"]'}, months)
        after = search_world.failed([row | {"rall": 0.5}], relevant, {"x": '[WHOLE QUERY FUSION/commerce] 유형 ["event"] [EXACT PERIOD] 2026-04-01 ~ 2026-04-30 | op=between'}, months)
        self.assertEqual((before["질의 나누기"], after["질의 나누기"]), (["x: kind", "x: month"], ["x: kind"]))
        self.assertEqual([(stage, set(names) - set(before[stage])) for stage, names in after.items()], [(stage, set()) for stage in search_world.STAGES])

    def test_a_question_asked_in_the_shop_leaves_it_only_for_a_document(self):
        def row(name, domain, **more):
            return {"id": name, "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": domain, **more}
        logs = {"stays": "[TRADE QUERY PROBE] 🛒", "sent away": "[MODE REROUTE / QUERY] 🔀 PO", "names a B/L": "[MODE REROUTE / QUERY] 🔀 BL", "names it in vain": "", "asked there": ""}
        rows = [row("stays", "commerce"), row("sent away", "commerce"), row("names a B/L", "shipping", asked_in="commerce"), row("names it in vain", "shipping", asked_in="commerce"), row("asked there", "shipping")]
        self.assertEqual(search_world.judge(rows, dict.fromkeys(logs, ["a"]), logs)["어디서 찾기"], (2, 4))

    def test_a_kind_on_the_way_is_understood_right(self):
        row = {"id": "q1", "kind": "customer→order→goods", "rall": 1.0, "hit1": 1.0, "domain": "commerce"}
        self.assertEqual(search_world.judge([row], {"q1": ["c"]}, search_world.by_question(LOG))["질의 나누기"], (1, 1))


class AcrossTests(unittest.TestCase):
    def test_a_record_found_by_words_is_no_walk_over_a_tie(self):
        """Crossing over was counted by what stands on the screen, so it was full marks while the app had crossed in 7 of 108 questions."""
        self.assertTrue(search_world.went_across("[AI-SEARCH] 🧭 [RELATION] 목표 'tracking' · 고정점 1건"))
        self.assertFalse(search_world.went_across("[AI-SEARCH] ⚪ [RELATION] 목표 'order' · 고정점 1건에서 이어진 문서가 없어"))


if __name__ == "__main__":
    unittest.main()
