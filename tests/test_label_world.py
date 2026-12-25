import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import label_world  # noqa: E402

GENERATOR = '''
from dataclasses import dataclass
from types import SimpleNamespace as S

@dataclass
class Col:
    label: str
    text: str
    truth_field: str = ""
    truth_value: object = None

SHOPS = [S(key="oak", lang="en", theme="flat")]

def build_world(shop):
    return {}

def truth_of(cols):
    return {c.truth_field: c.truth_value for c in cols if c.truth_field}

def goods(shop, record, detail):
    return [Col("Price", "48", "sale_price", 48), Col("Unit cost", "30", "supply_price", 30), Col("Points", "5"), Col("Shipping", "free above 50", "shipping_fee", None)]

COLS_OF = {"goods": goods}

def pages_for(shop, world):
    for price in (None, 7):
        truth_of([Col("Item", "Mug", "title", "Mug"), Col("Price", str(price), "sale_price", price), Col("Points", "5"), Col("Shipping & more", "free", "shipping_fee", None), Col("Colour", "red", "color", "red")])
    head = "".join(f"<th>{name}</th>" for name in ("Item", "Price", "Points", "Shipping &amp; more"))
    yield {"page_id": "list", "layout": "list", "url": "u", "page_type": "goods"}, f"<table><tr>{head}</tr></table>"
    cols = COLS_OF["goods"](shop, {}, True)
    truth_of(cols)
    yield {"page_id": "p1", "layout": "detail", "url": "u1", "page_type": "goods"}, "<dl>" + "".join(f"<dt>{c.label}<dd>{c.text}" for c in cols)
'''


class LabelWorldTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        place = self.repo / "SyntheticData" / "commerce"
        place.mkdir(parents=True)
        (place / "generate_commerce_pages.py").write_text(textwrap.dedent(GENERATOR), encoding="utf-8")
        sys.modules.pop("generate_commerce_pages", None)
        self.addCleanup(lambda known=list(sys.path): (sys.modules.pop("generate_commerce_pages", None), sys.path.__setitem__(slice(None), known)))

    def page(self):
        pages = label_world.pages(self.repo)
        self.assertEqual([page["id"] for page in pages], ["p1"], "a list is no detail page")
        return pages[0]

    def test_a_list_names_its_columns_once(self):
        page = label_world.pages(self.repo, layout="list")[0]
        self.assertEqual(page["labels"], [["Item", "", "title"], ["Price", "", "sale_price"], ["Points", "", ""], ["Shipping & more", "", ""]], "the first row has no price, the column does; no word on the page says that red is a colour")
        log = "✨ [HEADER COSINE MAP] Header 'Goods > Item' → Field 'title' | Score\n ✨ [HEADER COSINE MAP] Header 'Points' → Field 'sale_price' | Score\n[HEADER UNMAPPED] Field 'code'"
        self.assertEqual(label_world.headers(log), {"title": "Item", "sale_price": "Points"})
        self.assertEqual(label_world.count_columns(page, label_world.headers(log)), {"wanted": 2, "right": 1, "wrong": 1, "free": 2, "left": 1})
        # A field nobody asked for is still a wrong one, and a column the page does not have counts for nothing.
        self.assertEqual(label_world.count_columns(page, {"code": "Points", "title": "Name"}), {"wanted": 2, "right": 0, "wrong": 1, "free": 2, "left": 1})

    def test_the_same_page_can_be_drawn_with_other_labels(self):
        drafts = self.repo / "drafts"
        drafts.mkdir()
        (drafts / "en-goods.json").write_text('{"sale_price": ["Cost", "You pay", "Selling price"], "supply_price": ["cost", "We pay"]}', encoding="utf-8")
        for turn, price in ((0, "You pay"), (1, "Selling price"), (2, "You pay")):
            page = label_world.renamed(self.repo, drafts, self.repo / "new", turn)[0]
            self.assertEqual([row[0] for row in page["labels"]], [price, "We pay", "Points", "Shipping"], "a name for two fields is not used")
            self.assertIn(f"<dt>{price}<dd>48", Path(page["path"]).read_text(encoding="utf-8"))
        self.assertEqual(self.page()["labels"][0][0], "Price", "the world itself is as before")

    def test_a_text_that_was_torn_is_not_in_the_lines(self):
        page = {"rows": {"A-1": ["A-1", "Oslo Road 5", "-"], "A-2": ["A-2", "Oslo Road 5"]}}
        self.assertEqual(label_world.texts_in_lines(page, "td | A-1\ntd | Oslo Road  5\ntd | -\ntd | A-2"), ([], 4))
        self.assertEqual(label_world.texts_in_lines(page, "td | A-1\ntd | Oslo\ntd | Road 5\ntd | -"), (["Oslo Road 5", "A-2"], 4))
        self.assertEqual(label_world.texts_in_lines({"labels": [["Price", "48", "sale_price"], ["Points", "", ""]]}, "input[value=\"48\"] | 48"), ([], 1))

    def test_a_way_that_never_answers_gets_nothing(self):
        # Eight of ten fields are asked for, whoever answers.
        self.assertEqual(label_world.surest([], 10), (0, 8))
        self.assertEqual(label_world.surest([(0.9, True)] * 5, 10), (5, 8), "a missing answer is as bad as a wrong one")
        unsure = [(0.9, True)] * 8 + [(0.01, False)] * 5
        self.assertEqual(label_world.surest(unsure, 10), (8, 8), "answers that are known to be weak do no harm")
        self.assertEqual(label_world.surest([(0.9, False), *unsure], 10), (7, 8), "a wrong one that is sure does")

    def test_the_generator_says_which_label_names_which_field(self):
        page = self.page()
        table = {"labels": ["Price", "Unit cost", "Points", "Shipping", "Price"], "values": ["48", "30", "5", "free above 50", "12"], "fields": ["sale_price", "supply_price", "title"]}
        right = label_world.truth(table, page)
        # A price in another table of the page is not the price of the record, and a fee that is not a number names no value.
        self.assertEqual(right, ["sale_price", "supply_price", None, None, None])
        self.assertEqual(label_world.count(table, right, {"sale_price": 1, "supply_price": 1, "title": 2}), {"wanted": 2, "right": 1, "wrong": 2, "free": 3, "left": 2})
        self.assertEqual(label_world.total([label_world.count(table, right, {"sale_price": 0}), label_world.count(table, right, {})]),
                         {"wanted": 4, "right": 1, "wrong": 0, "free": 6, "left": 6})
        self.assertEqual(label_world.on_top(table, right, [0, 0, 1, None, 2]), [("Price", True), ("Unit cost", False)])
        self.assertEqual(label_world.missed(table, right, {"sale_price": 1, "supply_price": 1, "title": 2}), ["sale_price"])
        self.assertEqual(label_world.missed(table, right, {}), ["sale_price", "supply_price"])

    def test_the_table_inside_an_order_also_names_what_was_ordered(self):
        page = {"labels": [["Items", "Mug + 1 more", "goods"], ["Coupon", "Mug", ""]], "lists": {"goods": "Mug"}}
        table = {"labels": ["Items", "Item", "Coupon", "Item"], "values": ["Mug + 1 more", "Mug", "Mug", "Kettle"], "fields": ["goods"]}
        self.assertEqual(label_world.truth(table, page), ["goods", "goods", None, None])

    def test_a_twin_of_the_field_is_no_mistake_but_no_hit_either(self):
        table = {"labels": ["Barcode"], "values": ["8801"], "fields": ["gtin", "barcode"]}
        self.assertEqual(label_world.count(table, ["barcode"], {"gtin": 0}), {"wanted": 1, "right": 0, "wrong": 0, "free": 0, "left": 0})
        self.assertEqual(label_world.count(table, ["barcode"], {"gtin": 0, "barcode": 0})["right"], 1)


if __name__ == "__main__":
    unittest.main()
