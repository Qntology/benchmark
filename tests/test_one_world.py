"""The world the three projects run through together: which records a screen ties to each other, and which of the ties the app kept."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import one_world  # noqa: E402

SHOP = "a.test"
LIST = """<nav><a href="/admin/coupon/view?cp_id=CP9">advert</a></nav><main><a href="?page=2">2</a><table><tr><th>Order</th></tr>
<tr><td><a href="/admin/order/view?od_id=O1">O1</a></td><td><a href="/admin/goods/edit?it_id=G1">Kettle</a></td><td><a href="/admin/coupon/view?cp_id=CP1">Welcome</a></td></tr>
<tr><td><a href="/admin/order/view?od_id=O2">O2</a></td><td><a href="/admin/goods/edit?it_id=G1">Kettle</a></td><td>-</td></tr></table></main>"""
EVENT = """<main><a href="/admin/event/view?ev_id=EV1">EV1</a><table><tr><td><a href="/admin/goods/edit?it_id=G1">G1</a></td></tr>
<tr><td><a href="/admin/goods/edit?it_id=G2">G2</a></td></tr></table></main>"""


def tie(*records):
    return frozenset((SHOP, kind, number) for kind, number in records)


class OneWorldTests(unittest.TestCase):
    def test_a_screen_ties_the_record_of_a_row_to_everything_its_links_lead_to(self):
        ties = one_world.shown_ties(SHOP, "order", "list", "https://a.test/admin/order/list?page=1", LIST)
        self.assertEqual(ties, {tie(("order", "o1"), ("goods", "g1")), tie(("order", "o1"), ("coupon", "cp1")), tie(("order", "o2"), ("goods", "g1"))},
                         "a menu, a page number and the head of the table tie nothing")
        ties = one_world.shown_ties(SHOP, "event", "detail", "https://a.test/admin/event/view?ev_id=EV1", EVENT)
        self.assertEqual(ties, {tie(("event", "ev1"), ("goods", "g1")), tie(("event", "ev1"), ("goods", "g2"))})

    def test_a_tie_the_app_did_not_keep_is_named(self):
        """Every value of the order was right and the counters were full, but the questions over its coupon found nothing."""
        known = {("order", "O1"): 11, ("goods", "G1"): 21, ("coupon", "CP1"): 31, ("order", "O2"): 12, ("event", "EV1"): 41, ("goods", "G2"): 22}
        items = [{"cc": "0xshop", "type": "order", "data": {"no": "o1", "goods": 21, "event": 0}}, {"cc": "0xshop", "type": "order", "data": {"no": "O2", "goods": 21}},
                 {"cc": "0xshop", "type": "event", "data": {"no": "ev1", "goods": [{"index": 21, "title": "Kettle"}, {"index": 22}]}}]
        store = [{"id": "keys", "keys": [["commerce", SHOP, kind, number, index] for (kind, number), index in known.items()], "cc": [[SHOP, "0xshop"]]}, {"id": "dump", "items": items}]
        with tempfile.TemporaryDirectory() as folder:
            plan = []
            for name, kind, layout, url, html in (("list", "order", "list", "https://a.test/admin/order/list", LIST), ("event", "event", "detail", "https://a.test/admin/event/view?ev_id=EV1", EVENT)):
                (Path(folder) / name).write_text(html, encoding="utf-8")
                plan.append({"url": url, "path": str(Path(folder) / name), "truth_type": kind, "truth_layout": layout})
            files = [Path(folder) / "pages.jsonl", Path(folder) / "asked.jsonl"]
            for file, lines in zip(files, (plan, store)):
                file.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
            told = one_world.links(*files)
            self.assertTrue(told[0].startswith("STAGE 저장과 색인: 4 of 5 "), told[0])
            self.assertEqual(told[1], "FAILS 저장과 색인: coupon cp1 ~ order o1 (a.test)")
            self.assertEqual(told[2], "TIES coupon-order 0 of 1, event-goods 2 of 2, goods-order 2 of 2")
            # The coupon may just as well know its order: the search walks both ways.
            items.append({"cc": "0xshop", "type": "coupon", "data": {"no": "CP1", "order": 11}})
            files[1].write_text("".join(json.dumps(line) + "\n" for line in store), encoding="utf-8")
            self.assertTrue(one_world.links(*files)[0].startswith("STAGE 저장과 색인: 5 of 5 "))

    def test_every_kind_of_question_is_asked_in_both_shops(self):
        """The world asks each kind in two of its four shops, so half of the links between the records were never asked for in ours."""
        if not (one_world.world() / "queries.py").is_file():
            self.skipTest("the world of the shops is not on this machine")
        rows = one_world.questions(one_world.world())
        kinds = {}
        for row in rows:
            kinds.setdefault(row["template"], set()).add(row["shop"])
            self.assertTrue(row["relevant"] and all(name.startswith(row["shop"] + ":") for name in row["relevant"]), row["id"])
        self.assertEqual(kinds, {f"C{number}": set(one_world.SHOPS) for number in range(1, 11)})
        first = {f"{shop['shop']}:order:{order['id']}": order["goods"][0] for shop in one_world.shops(one_world.world()) for order in shop["orders"]}
        for shop in one_world.SHOPS:
            asked = {first[name] for row in rows if row["template"] == "C4" and row["shop"] == shop for name in row["relevant"]}
            self.assertEqual(len(asked), 1, "the product that is asked for stands on the screen of every order that answers")
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        plan = [row["id"] for row in one_world.plans(one_world.world())["questions"] if row["kind"] == "search"]
        self.assertEqual((len(plan), len(set(plan)), {name.split("-")[0] for name in plan}), (80, 80, set(kinds)))


if __name__ == "__main__":
    unittest.main()
