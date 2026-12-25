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
        self.assertEqual([search_world.on_the_way(kind) for kind in ("order→tracking", "PO→BL×2", "goods+month→order", "goods")], [{"order", "tracking"}, {"po", "bl"}, {"goods", "month", "order"}, {"goods"}])
        self.assertEqual({name: search_world.understood(log) for name, log in search_world.by_question(LOG).items()}, {"q1": ["order", "tracking"], "q2": ["CI"], "q3": []})

    def test_every_stage_is_counted_for_what_it_can_lose(self):
        rows = [{"id": "q1", "kind": "order→tracking", "rall": 0.5, "hit1": 1.0, "domain": "commerce"}, {"id": "q2", "kind": "PO→BL×2", "rall": 1.0, "hit1": 0.0, "domain": "shipping"},
                {"id": "q3", "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": "commerce"}]
        relevant = {"q1": ["a", "b"], "q2": ["c", "d"], "q3": ["e"]}
        found = search_world.judge(rows, relevant, search_world.by_question(LOG))
        self.assertEqual(found, {"어디서 찾기": (2, 2), "질의 나누기": (1, 2), "후보 모으기": (3, 5), "순위 합치기": (1, 3), "건너가기": (3, 4)}, "every question counts for the ranking, also one that never got there; a question without a link has no way to go")

    def test_the_failed_questions_are_known_by_name(self):
        rows = [{"id": "q1", "kind": "order→tracking", "rall": 0.25, "hit1": 1.0, "domain": "commerce"}, {"id": "q3", "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": "commerce"}]
        relevant = {"q1": ["a", "b", "c", "d"], "q3": ["e"]}
        found, names = search_world.judge(rows, relevant, search_world.by_question(LOG)), search_world.failed(rows, relevant, search_world.by_question(LOG))
        self.assertEqual({stage: total - right for stage, (right, total) in found.items()}, {stage: len(failed) for stage, failed in names.items()})
        self.assertEqual((names["후보 모으기"], names["순위 합치기"], names["어디서 찾기"]), (["q1 #1", "q1 #2", "q1 #3", "q3"], ["q3"], []))

    def test_a_question_asked_in_the_shop_leaves_it_only_for_a_document(self):
        def row(name, domain, **more):
            return {"id": name, "kind": "goods", "rall": 0.0, "hit1": 0.0, "domain": domain, **more}
        logs = {"stays": "[TRADE QUERY PROBE] 🛒", "sent away": "[MODE REROUTE / QUERY] 🔀 PO", "names a B/L": "[MODE REROUTE / QUERY] 🔀 BL", "names it in vain": "", "asked there": ""}
        rows = [row("stays", "commerce"), row("sent away", "commerce"), row("names a B/L", "shipping", asked_in="commerce"), row("names it in vain", "shipping", asked_in="commerce"), row("asked there", "shipping")]
        self.assertEqual(search_world.judge(rows, dict.fromkeys(logs, ["a"]), logs)["어디서 찾기"], (2, 4))

    def test_a_kind_on_the_way_is_understood_right(self):
        row = {"id": "q1", "kind": "customer→order→goods", "rall": 1.0, "hit1": 1.0, "domain": "commerce"}
        self.assertEqual(search_world.judge([row], {"q1": ["c"]}, search_world.by_question(LOG))["질의 나누기"], (1, 1))


if __name__ == "__main__":
    unittest.main()
