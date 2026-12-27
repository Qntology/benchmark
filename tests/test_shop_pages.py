import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import shop_pages  # noqa: E402

HTML = """<html><head><title>Kettle</title></head><body><header><nav><a>Orders</a><a>Products</a></nav></header>
<main><h2>Product</h2><table><tr><td>Name</td><td>Steel kettle</td></tr><tr><td>Price</td><td>48</td></tr></table><input value="blue"></main>
<footer>Oak Lane 5</footer></body></html>"""
SPEC = {"page_id": "p1", "page_type": "goods", "layout": "detail", "lang": "en", "theme": "flat", "shop": "oak",
        "fields": {"id,link": "K1", "title": "Steel kettle", "price": 48, "color": "blue", "weight": None, "stock": 7}}
LOG = """=== [PROCESS] * Task p1 started processing.
[FILTERED PUG] Line 0 : head | Orders at Oak
[FILTERED PUG] Line 1 : td | Name
[FILTERED PUG] Line 2 : td | Steel kettle
[FILTERED PUG] Line 4 : | 48
[FILTERED PUG] Line 5 : footer | Oak Lane 5
[DETAIL PAIR] Line 2 | Section: '' | Label: 'Name' | Value: 'Steel kettle'
[DETAIL PAIR] Line 4 | Section: '' | Label: 'Price' | Value: '48'
[EXCLUSIVE ASSIGN] 'title' (Text) <- Line 1 | "td | Name"
[DETAIL PAIR COSINE MAP] Label 'Name' → Field 'title' | Line 2 | Value: "Steel kettle"
[EXCLUSIVE ASSIGN] 'size' (Numeric) <- Line 4 | "td | 48"
  mapped without LLM: "title": "Steel kettle"
✅ Extracted: "size": "48"
"""


def scorer():
    return shop_pages.Scorer(lambda value, text: str(value) == shop_pages.text_of(text),
                             lambda name, value, data: data.get(name) == value)


class ShopPagesTests(unittest.TestCase):
    def setUp(self):
        self.page = shop_pages.page_from(SPEC, HTML, ["title", "price", "color", "size", "weight", "tags", "traffic_insight"], scorer())

    def test_only_what_the_page_shows_counts(self):
        self.assertEqual(self.page.shows, {"title": "Steel kettle", "price": 48, "color": "blue"})
        self.assertEqual(self.page.lacks, ["size", "weight"], "what the app composes itself is not missing on the page")
        self.assertEqual(self.page.frame, ["Orders", "Products", "Oak Lane 5"])

    def test_a_list_is_counted_record_by_record(self):
        spec = {"page_id": "l1", "page_type": "order", "layout": "list", "items": [{"id,link": "A1", "amount": 48, "goods": "Mug", "status": "not shown"}, {"id,link": "A2", "amount": 7}]}
        page = shop_pages.page_from(spec, "<main><td>A1</td><td>48</td><td>Mug</td><td>A2</td><td>7</td></main>", [], scorer())
        self.assertEqual(page.rows, {"A1": {"amount": 48, "goods": "Mug"}, "A2": {"amount": 7}})
        items = [{"type": "order", "text": "order A1", "data": {"link": "/view?id=a1", "amount": 48, "goods": "Cup"}}]
        row = 'x Successfully Merged Extracted Item 1/1: {"id":"A-1","link":"/view?id=a1"}\n'
        log = "Classified Page Type: goods\n" + row
        count = {stage: (sum(rows.values()), len(rows)) for stage, rows in shop_pages.judge_page(page, log, items, scorer()).items()}
        self.assertEqual(count, {"언어 알기": (0, 0), "유형 정하기": (0, 1), "목록과 상세": (1, 1), "행 나누기": (2, 3), "저장과 색인": (2, 5)})
        rows = shop_pages.judge_page(page, log + row.replace("A-1", "ID"), items, scorer())["행 나누기"]
        self.assertFalse(rows["no other rows"], "a header that was read as a record is one row too many")
        # Without a judgement in the log the saved records say what the page was taken for; a page nobody opened is no list.
        self.assertTrue(shop_pages.judge_page(page, "known address", items, scorer())["유형 정하기"]["kind"])
        self.assertFalse(any(any(rows.values()) for rows in shop_pages.judge_page(page, "", [], scorer()).values()))

    def test_a_row_whose_record_was_known_from_its_own_page_is_not_lost(self):
        spec = {"page_id": "l1", "page_type": "order", "layout": "list", "items": [{"id,link": "A1", "amount": 48}, {"id,link": "CP7", "amount": 7}]}
        page = shop_pages.page_from(spec, "<main><td>A1</td><td>48</td><td>CP7</td><td>7</td></main>", [], scorer())
        log = 'x Merged\n✅ Successfully Merged Extracted Item 1/2: {"id":"A1"}\n✅ Successfully Merged Extracted Item 2/2: {"id":"EV9"}\n'
        known = [{"type": "tracking", "data": {"no": "31", "amount": 0}, "text": "parcel of A1"}, {"type": "order", "data": {"no": "a1", "link": "/view?id=a1", "amount": 48}}]
        # The coupon's row carries the number of the event it links to; that its text says CP7 does not make it the coupon's record.
        changed = [{"type": "order", "data": {"no": "ev9", "link": "/event?id=ev9", "amount": 7}, "text": "coupon CP7"}]
        checks = shop_pages.judge_page(page, log, changed, scorer(), known + changed)
        self.assertEqual(checks["행 나누기"], {"A1": True, "CP7": False, "no other rows": False})
        self.assertEqual({name: ok for name, ok in checks["저장과 색인"].items() if "twice" not in name}, {"A1 amount": True, "CP7 amount": False})
        # The page of an address the app knows has no judgement; the order it was merged with came from a detail page.
        merged = [{"type": "order", "data": {"no": "a1", "detail": 1, "amount": 48}}]
        self.assertTrue(shop_pages.judge_page(page, log, merged, scorer())["목록과 상세"]["layout"])
        # Two shops can use one number: what this page changed goes first.
        other = [{"type": "order", "data": {"no": "A1", "amount": 12}}]
        self.assertFalse(shop_pages.judge_page(page, log, other, scorer(), known)["저장과 색인"]["A1 amount"])

    def test_a_record_another_page_had_only_named_counts_as_it_was_kept_in_the_end(self):
        """The page of an event names its goods. When the list of goods fills them in, they get no new date and are not among what the list changed."""
        spec = {"page_id": "goods", "page_type": "goods", "layout": "list", "items": [{"id,link": "G1", "stock": 5}, {"id,link": "G2", "stock": 7}]}
        page = shop_pages.page_from(spec, "<main><td>G1</td><td>5</td><td>G2</td><td>7</td></main>", [], scorer())
        log = '✅ Successfully Merged Extracted Item 1/2: {"id":"G1"}\n✅ Successfully Merged Extracted Item 2/2: {"id":"G2"}\n'
        named, filled, own = ({"id": name, "type": "goods", "data": data} for name, data in (("0x1", {"no": "", "link": ""}), ("0x1", {"no": "g1", "stock": 5}), ("0x2", {"no": "g2", "stock": 7})))
        rows = [{"id": "event", "items": [named]}, {"id": "goods", "items": [own]}]

        def right(end):
            changed, after = shop_pages.kept(rows, end)
            return {name: ok for name, ok in shop_pages.judge_page(page, log, changed["goods"], scorer(), after["goods"])["저장과 색인"].items() if "twice" not in name}
        self.assertEqual(right([]), {"G1 stock": False, "G2 stock": True})
        self.assertEqual(right([filled, own]), {"G1 stock": True, "G2 stock": True})
        self.assertEqual(right([{**filled, "data": {"no": "g1"}}, own]), {"G1 stock": False, "G2 stock": True}, "what the store does not hold in the end is lost")

    def test_a_day_is_the_same_in_either_order(self):
        self.assertTrue(shop_pages.same_day("2026-06-04", "04/06/2026 04:49") and shop_pages.same_day("2026-06-04", "06/04/2026") and shop_pages.same_day("2026-08-05", "5. 8. 2026"))
        self.assertFalse(shop_pages.same_day("2026-06-04", "04/07/2026") or shop_pages.same_day("2026-06-04", "104/06/2026") or shop_pages.same_day("48", "04/06/2026"))

    def test_the_language_is_what_the_app_said_last(self):
        page = shop_pages.page_from(SPEC, HTML.replace("<html>", '<html lang="cs">'), [], scorer())
        self.assertEqual(page.lang, "cs")
        early, late = "[Scheduler] [DOC LANG] Early detection (cache-independent): 'cs'\n", "[Scheduler] Deterministic Detected Language: ko\n"
        self.assertEqual([shop_pages.judge_page(page, log, [], scorer())["언어 알기"]["language"] for log in (early, early + late, "")], [True, False, False])
        self.assertEqual(shop_pages.language_in("Detected Language: zh-hans"), "zh")
        said = "[PAGE TYPE BY LABELS] 라벨 6개 | order 0.1 | 'goods' 로는 설명되지 않아 'event' 로 바로잡습니다"
        self.assertEqual((shop_pages.kind_in(said), shop_pages.kind_in(said + "\nClassified Page Type: coupon"), shop_pages.kind_in("")), ("event", "coupon", None))

    def test_a_value_of_the_row_may_not_stand_at_a_second_field(self):
        spec = {"page_id": "l1", "page_type": "tracking", "layout": "list", "items": [{"id,link": "31", "carrier": "Swiftline", "amount": 48}, {"id,link": "32", "carrier": "Harbor", "recipient": "Ann"}]}
        page = shop_pages.page_from(spec, "<main><td>31</td><td>Swiftline</td><td>48</td><td>Coupon A</td><td>32</td><td>Harbor</td><td>Ann</td></main>", [], scorer())
        say = "✅ Successfully Merged Extracted Item {}: {}\n"

        def twice(first):
            rows = shop_pages.judge_page(page, "log\n" + say.format("1/2", first) + say.format("2/2", '{"id":"32","carrier":"Harbor"}'), [], scorer())["저장과 색인"]
            return rows["31 (no value twice)"], rows["32 (no value twice)"]
        self.assertEqual(twice('{"id":"31","link":"/a/31","carrier":"Swiftline","amount":"48"}'), (True, True))
        self.assertEqual(twice('{"id":"31","carrier":"Swiftline","sender_name":"Swiftline"}'), (False, True), "the list shows no sender")
        self.assertEqual(twice('{"id":"31","carrier":"Swiftline","recipient":"Swiftline"}'), (True, True), "a wrong value of a column the list has is counted at its own field")
        self.assertEqual(twice('{"id":"31","carrier":"Swiftline","card":"Coupon A"}'), (True, True), "a column without a truth is counted where columns are placed")

    def test_every_stage_is_counted_against_the_same_truths(self):
        checks = shop_pages.follow(self.page, shop_pages.by_task(LOG)["p1"], {"title": "Steel kettle"}, scorer())
        self.assertEqual(list(checks), list(shop_pages.STAGES))
        count = {stage: (sum(rows.values()), len(rows)) for stage, rows in checks.items()}
        # Kept: title and price, not the colour. Gone: the menu, not the footer.
        self.assertEqual(count["틀 벗기기"], (4, 6))
        self.assertEqual(count["쌍 만들기"], (2, 3))
        self.assertEqual(checks["필드에 배정"], {"title": True, "price": False, "color": False}, "the label decides before the line does")
        # The title is read out; the price went into a field the page does not show.
        self.assertEqual({name for name, ok in checks["모델로 채우기"].items() if not ok}, {"price", "color", "empty: size"})
        self.assertEqual(count["저장과 색인"], (1, 3))
        totals = [len(rows) for rows in shop_pages.follow(self.page, "", {}, scorer()).values()]
        self.assertEqual(totals, [len(rows) for rows in checks.values()], "a page that was not reached is counted all the same")
        self.assertFalse(any(any(rows.values()) for rows in shop_pages.follow(self.page, "", {}, scorer()).values()))

    def test_a_plan_with_papers_in_it_gives_its_pages(self):
        """The shared world reads screens and papers in one go. The counter of the screens took a PDF for a page and stopped."""
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo)
        for folder in ("crates/logis-bias/src", "world/output_html", "world/input_yamls"):
            (repo / folder).mkdir(parents=True)
        (repo / "crates/logis-bias/src/full_bias.json").write_text('{"en": {"goods": {"title": ""}}}', encoding="utf-8")
        (repo / "world/output_html/p1.html").write_text(HTML, encoding="utf-8")
        (repo / "world/input_yamls/p1.yaml").write_text(json.dumps({name: value for name, value in SPEC.items() if name != "page_id"}), encoding="utf-8")
        plan = [{"id": "p1", "kind": "html", "path": str(repo / "world/output_html/p1.html")}, {"id": "c1", "kind": "document", "path": str(repo / "nowhere.pdf")}]
        (repo / "plan.jsonl").write_text("\n".join(json.dumps(row) for row in plan), encoding="utf-8")
        self.assertEqual([page.name for page in shop_pages.load(repo, repo / "plan.jsonl", scorer())], ["p1"])

    def test_a_value_without_a_label_is_not_asked_for_one(self):
        """A shop writes the name and the state in a box above the labels. Nobody can pair them with a label; the app puts them at their field by
        their place, and was counted as wrong at two stages in every round."""
        def page(html):
            return shop_pages.page_from({**SPEC, "fields": {"id,link": "K1", "title": "Steel kettle", "status": "Sold out", "price": 48, "color": "blue"}}, html, [], scorer())

        box = "<main><h1>Product</h1><section><img src='x'><p><a>K1</a></p><p>Steel kettle</p><p>Sold out</p></section>"
        shop = page(box + "<ul><li><span>Price</span><span>48</span></li><li><span>Colour</span><span>blue</span></li></ul></main>")
        self.assertEqual(shop.bare, {"title", "status"})
        for labelled in ("<table><tr><th>Name</th><th>State</th></tr><tr><td>Steel kettle</td><td>Sold out</td></tr></table>",
                         "<p><b>Name:</b> Steel kettle</p><section><p><b>State:</b> Sold out</p></section>",
                         "<dl><dt>Name</dt><dd>Steel kettle</dd><dt>State</dt><dd>Sold out</dd></dl>",
                         "<form><p><label>Name</label><input value='Steel kettle'></p><p><label>State</label><input value='Sold out'></p></form>"):
            self.assertEqual(page(f"<main><h1>Product</h1>{labelled}</main>").bare, frozenset(), labelled)
            self.assertEqual(page(f"{box}{labelled}</main>").bare, frozenset(), "said twice, once with a label")
        log = """[FILTERED PUG] Line 3 : p | Steel kettle
[EXCLUSIVE ASSIGN] 'category' (Text) <- Line 3 | "| Sold out"
   ⚡ [CELL ANSWER] Successfully mapped without LLM: "status": "Sold out"
"""
        checks = shop_pages.follow(shop, log, {"status": "Sold out"}, scorer())
        self.assertEqual(checks["쌍 만들기"], {"price": False, "color": False}, "only what the page labels is asked for a label")
        self.assertEqual(checks["필드에 배정"], {"title": False, "status": True, "price": False, "color": False}, "its place put the state at its field")


class Stars(unittest.TestCase):
    def test_a_rating_that_is_drawn_is_a_number_that_the_page_shows(self):
        from benchloop import shop_pages
        self.assertEqual([shop_pages.stars(text) for text in ("★★★★☆", "★ ★ ★ ½", "☆☆☆☆☆", "4", "", "★ new")], [4, 3.5, 0, None, None, None])


if __name__ == "__main__":
    unittest.main()
