"""The world the three projects run through together: which records a screen ties to each other, and which of the ties the app kept."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import one_world  # noqa: E402
from benchloop import evidence  # noqa: E402
from benchloop.office_documents import Document  # noqa: E402

SHOP = "a.test"
LIST = """<nav><a href="/admin/coupon/view?cp_id=CP9">advert</a></nav><main><a href="?page=2">2</a><table><tr><th>Order</th></tr>
<tr><td><a href="/admin/order/view?od_id=O1">O1</a></td><td><a href="/admin/goods/edit?it_id=G1">Kettle</a></td><td><a href="/admin/coupon/view?cp_id=CP1">Welcome</a></td></tr>
<tr><td><a href="/admin/order/view?od_id=O2">O2</a></td><td><a href="/admin/goods/edit?it_id=G1">Kettle</a></td><td>-</td></tr></table></main>"""
EVENT = """<main><a href="/admin/event/view?ev_id=EV1">EV1</a><table><tr><td><a href="/admin/goods/edit?it_id=G1">G1</a></td></tr>
<tr><td><a href="/admin/goods/edit?it_id=G2">G2</a></td></tr></table></main>"""


def tie(*records):
    return frozenset((SHOP, kind, number) for kind, number in records)


class OneWorldTests(unittest.TestCase):
    @unittest.skipUnless(one_world.world().is_dir(), "needs the world of logis-center")
    def test_the_values_of_the_papers_go_to_the_leg_that_reads_them(self):
        """Under the name 필드에 배정 a lost value of a paper would be handed to premium-discount, whose leg has that name."""
        store = "".join(json.dumps(line) + "\n" for line in ({"id": "keys", "keys": []}, {"id": "dump", "items": []}))  # every paper is lost
        legs = {leg.get("counted_as") or leg["stage"]: leg["axis"] for leg in json.loads((ROOT / "benchmarks" / "one-world.json").read_text(encoding="utf-8"))["legs"]}
        with tempfile.TemporaryDirectory() as folder:
            asked, out = Path(folder) / "asked.jsonl", Path(folder) / "evidence.log"
            asked.write_text(store, encoding="utf-8")
            for axis, whose in (("benchmark.one-world", {"logis-center.fields"}), ("logis-center.fields", {"premium-discount.relative"})):
                failed = evidence.gather(out, [], [f"scripts/one_world.py papers {asked.as_posix()}"], [], ROOT, axis=axis)
                counted = re.findall(r"^STAGE (.+?): 0 of [1-9]", out.read_text(encoding="utf-8"), re.MULTILINE)
                self.assertEqual((failed, {legs[stage] for stage in counted}), ([], whose), axis)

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
            plan.append({"id": "copper_CI1", "kind": "document", "path": str(Path(folder) / "nowhere.pdf"), "truth_type": "CI"})  # the plan holds the papers too, and they tie nothing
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
            own = row["shop"] + ("_" if row["domain"] == "shipping" else ":")
            self.assertTrue(row["relevant"] and all(name.startswith(own) for name in row["relevant"]), row["id"])
        self.assertEqual(kinds, {name: set(one_world.SHOPS) for name in [f"C{number}" for number in range(1, 11)] + [f"R{number}" for number in range(1, 8)]})
        self.assertEqual({row["host"] for row in rows if row["domain"] == "shipping"}, {""}, "papers belong to no shop's screen")
        first = {f"{shop['shop']}:order:{order['id']}": order["goods"][0] for shop in one_world.shops(one_world.world()) for order in shop["orders"]}
        for shop in one_world.SHOPS:
            asked = {first[name] for row in rows if row["template"] == "C4" and row["shop"] == shop for name in row["relevant"]}
            self.assertEqual(len(asked), 1, "the product that is asked for stands on the screen of every order that answers")
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        plans = one_world.plans(one_world.world())
        plan = [row["id"] for row in plans["questions"] if row["kind"] == "search"]
        self.assertEqual((len(plan), len(set(plan)), {name.split("-")[0] for name in plan}), (108, 108, set(kinds)))
        papers = [row for row in plans["pages"] if row["kind"] == "document"]
        self.assertEqual((len(papers), {Path(row["path"]).is_file() for row in papers}), (14, {True}))

    def test_a_paper_is_counted_by_its_fields_and_by_what_it_refers_to(self):
        """The leg that reads papers was blind: the relay had screens only, so nobody could see whether a paper is read at all."""
        paper = {"code": "CI", "number": "CI-1", "refs": ["BL-1", "PO-9"]}
        seed = {"data": {"doc_type": "CI", "doc_number": "CI-1", "issue_date": "2026-06-07", "currency": "JPY", "incoterms": "",
                         "line_items": [{"item_code": "CL1", "quantity": 240, "unit_price": 2100.0}, {"item_code": "CL2", "quantity": 7}]}}
        saved = {"no": "CI-1", "doc_type": "CI", "doc_number": "ci 1", "issue_date": "2026-06-07T00:00:00Z", "currency": "", "rel_bl": 7,
                 "line_items": [{"item_code": "CL1", "quantity": "240", "unit_price": "2,100"}]}
        lines = [{"id": "keys", "keys": [["shipping", "h", "CI", "CI-1", 5], ["shipping", "h", "BL", "BL-1", 7]]}, {"id": "dump", "items": [{"type": "CI", "data": saved}]}]
        found = one_world.of_papers(lines, [(paper, seed)], {})
        self.assertEqual([name for name, ok in found["필드에 배정"].items() if not ok], ["CI CI-1 currency", "CI CI-1 CL2 item_code", "CI CI-1 CL2 quantity"])
        self.assertEqual((len(found["필드에 배정"]), found["저장과 색인"]), (9, {"CI CI-1 ~ BL BL-1": True}), "an order no paper shows is no tie")
        for lines_of, right in (([{"description": "Fan / Slippers"}], True), ([{"description": "Fan"}, {"description": "Slippers"}], True), ([{"description": "Fan"}], False)):
            goods = [lines[0], {"id": "dump", "items": [{"type": "BL", "data": {"no": "BL-1", "line_items": lines_of}}]}]
            self.assertEqual(one_world.of_papers(goods, [({"code": "BL", "number": "BL-1", "refs": []}, {"data": {"description": "Fan / Slippers"}})], {})["필드에 배정"], {"BL BL-1 description": right})
        lost = one_world.of_papers([lines[0], {"id": "dump", "items": []}], [(paper, seed)], {})
        self.assertFalse(any(lost["필드에 배정"].values()) or any(lost["저장과 색인"].values()), "a paper that was not saved has nothing right")

    def test_the_parties_of_a_policy_are_known_by_the_role_printed_above_them(self):
        """The insurer and the insured exchanged, and still 260 of 260: any role beside the name was enough."""
        heads = one_world.headings(["<b>Parties</b>:", "&nbsp;<b>Insurer</b>:", "&nbsp;&nbsp;<b>Name</b>: Harrow plc", "&nbsp;<b>Assured</b>:", "&nbsp;&nbsp;<b>Name</b>: Bramble Ltd.", "&nbsp;&nbsp;<b>Address</b>: 14 Wharf Road"])
        self.assertEqual(heads, {"Harrow plc": "Insurer", "Bramble Ltd.": "Assured", "14 Wharf Road": "Assured"})
        known = [({"code": "IP", "number": "IP-1", "refs": [], "stem": "p"}, {"data": {"sender_name": "Harrow plc", "recipient_name": "Bramble Ltd."}})]
        a, b = "Harrow plc", "Bramble Ltd."
        for said, right in (([("Insurer", a), ("ASSURED", b)], (True, True)), ([("Assured", a), ("Insurer", b)], (False, False)), ([("Insurer", a), (None, b)], (True, False)),
                            ([("Insurer", a), ("Underwriter", a), ("Assured", b)], (True, True)), ([("Assured", a), ("Insurer", a), ("Insurer", b), ("Assured", b)], (False, False))):
            parties, roles = [{"party_role": role, "party_name": name} for role, name in said], said
            store = [{"id": "keys", "keys": []}, {"id": "dump", "items": [{"type": "INS", "data": {"no": "IP-1", "other_parties": parties}}]}]
            self.assertEqual(tuple(one_world.of_papers(store, known, {"p": heads})["필드에 배정"].values()), right, roles)

    def test_the_pairs_of_a_paper_are_the_ones_the_app_says_it_made(self):
        """A probe went another way than the app and put 52 of 432 printed lines with a label. The app had all of them: a repair was made for a loss that was not there."""
        documents = [Document(name, "pdf", Path(name), [("Label", "value")] * 3) for name in ("copper_CI1", "copper_PL1", "copper_BL1")]
        log = """@@EVAL BEGIN copper_CI1 (1/3) document
[TRADING] 📄 문서를 2개 페이지로 분해했습니다. 라벨-값 행 5개를 구조로 복원했습니다.
@@EVAL END copper_CI1 ok=true 1.0s
@@EVAL BEGIN copper_PL1 (2/3) document
[TRADING] 📄 문서를 2개 페이지로 분해했습니다. 라벨-값 행 0개를 구조로 복원했습니다.
"""
        self.assertEqual(one_world.paired(log, documents), {"copper_CI1": 3, "copper_PL1": 0, "copper_BL1": 0})

    def test_a_line_has_to_stand_on_its_own_page(self):
        """One file holds an invoice and a packing list. A reader that gives both in one piece cannot say which number belongs to which."""
        document = Document("two", "pdf", Path("two"), [("Number", "CI-1"), ("Total", "480"), ("Number", "PL-1"), ("Total", "480")])
        second = [{"pages": ["Number: CI-1\nTotal: 480", "Number: PL-1\nTotal: 480"]}]
        for answer, right in (({"text": "Number: CI-1 Total: 480 Number: PL-1 Total: 480"}, [True, True, False, False]), (second[0], [True] * 4),
                              ({"pages": ["Number: CI-1 Total: 480 Number: PL-1", "Total: 480"]}, [True, True, False, True]), ({"pages": ["Number: CI-1", "", "Total: 480"]}, [False] * 4),
                              ({"text": "", "error": "cannot open"}, [False] * 4), ({}, [False] * 4)):
            self.assertEqual(list(one_world.on_their_page([answer], second, [document]).values()), right, answer)


if __name__ == "__main__":
    unittest.main()
