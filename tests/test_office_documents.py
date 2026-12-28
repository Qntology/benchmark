import importlib.util
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import evidence, project_profile  # noqa: E402
from benchloop import office_documents as docs  # noqa: E402


class OfficeDocumentTests(unittest.TestCase):
    def test_what_the_document_shows_is_the_truth(self):
        document = docs.Document("d1", "xlsx", Path("d1.xlsx"), [("정산월", "2026년 6월"), ("담당자", "정하늘"), ("증빙 합계", "17600"), ("비고", "없음")])
        answer = {"text": "td | 정산월\n  td | 2026년 6월\n  td | 정하늘\n  td | 17600", "pairs": [
            {"label": "정산월", "value": "2026년 6월"}, {"label": "합계:", "value": "17600"}, {"label": "담당자：", "value": "정하늘 (서명)", "all": "정하늘"}]}
        steps = docs.follow(document, answer)
        self.assertEqual(steps["read"], {"정산월": True, "담당자": True, "증빙 합계": True, "비고": False})
        # A value under another label did not arrive with its own.
        self.assertEqual(steps["pair"], {"정산월": True, "담당자": True, "증빙 합계": False, "비고": False})
        self.assertFalse(any(docs.follow(document, {"text": None, "error": "unreadable"})["read"].values()))

    def test_a_printed_page_shows_every_row_in_every_layout(self):
        document = docs.Document("d3", "xlsx", Path("d3.xlsx"), [("No.", "7"), ("Buyer & payer", "Oak <Ltd.>"), ("합계", "48,000")])
        for layout, cells in zip(docs.LAYOUTS, (3, 2, 2)):
            page = docs.page_of(document, layout)
            self.assertEqual(page.count("<tr>"), cells, layout)
            self.assertTrue(all(text in page for text in ("Buyer &amp; payer", "Oak &lt;Ltd.&gt;", "48,000", "합계")), layout)

    def test_a_tag_is_a_label(self):
        self.assertEqual(docs.tag_words("NetMassTonnes"), "Net Mass Tonnes")
        self.assertEqual(docs.fold("Net Mass\n | Tonnes"), docs.fold("net mass tonnes"))
        self.assertEqual(docs.fold("₩1,293,900"), docs.fold("₩1293900"))
        self.assertNotEqual(docs.fold("1,5"), docs.fold("15"), "a decimal comma stays")
        self.assertEqual(docs.fold("과제책\n임자  Kim"), docs.fold("과제책임자 Kim"), "Korean breaks a line without a space")

    def test_a_sheet_holds_a_date_as_a_number_and_shows_a_date(self):
        """All 200 documents of the world hold their dates as text. So nobody saw that a real date arrived as "Date | 46270"."""
        with tempfile.TemporaryDirectory() as folder:
            files = {document.name: document for document in docs.little_files(Path(folder))}
            sheet = zipfile.ZipFile(files["book-invoice"].path).read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn('<c r="B2" s="1"><v>46270</v></c>', sheet)
            self.assertIn('<c r="B4" s="0"><v>46270</v></c>', sheet, "the same number without the look of a date is a number")
            self.assertEqual(dict(files["book-invoice"].rows)["Date"], "2026-09-05")
            styles = zipfile.ZipFile(files["book-consegna"].path).read("xl/styles.xml").decode("utf-8")
            self.assertEqual(re.findall('numFmtId="(\\d+)"', styles), [str(number) for number in docs.CELLS.values()])
            as_numbers = "\n".join(f"{label} | {held}" for label, _, held, _ in docs.BOOKS["consegna"])
            self.assertEqual(sum(docs.follow(files["book-consegna"], {"text": as_numbers})["read"].values()), 1, "only the weight is what the sheet shows")
            self.assertIn("Johnson &amp; Johnson, R&amp;D", zipfile.ZipFile(files["letter-docx"].path).read("word/document.xml").decode("utf-8"))
            self.assertNotIn("Johnson & Johnson", zipfile.ZipFile(files["letter-hwpx"].path).read("Contents/section0.xml").decode("utf-8"))

    def test_an_empty_cell_keeps_its_place(self):
        """The texts of the goods were all there, and the supplier stood under the order number."""
        goods = docs.Document("goods", "xlsx", Path("goods.xlsx"), docs._under_names(docs.GOODS), docs.GOODS)
        kept = docs.follow(goods, {"text": "Sheet1\n" + "\n".join(" | ".join(row) for row in docs.GOODS)})
        self.assertTrue(all(kept["read"].values()) and all(kept["pair"].values()) and len(kept["pair"]) == 9)
        moved = docs.follow(goods, {"text": "\n".join(" | ".join(filter(None, row)) for row in docs.GOODS)})
        self.assertTrue(all(moved["read"].values()))
        self.assertEqual([name for name, ok in moved["pair"].items() if not ok], ["Supplier of INV-1", "Quantity of INV-1", "Total of INV-1"])
        self.assertFalse(any(docs.follow(goods, {"text": ""})["pair"].values()))

    def test_the_place_of_a_cell_reaches_the_card_too(self):
        spec = importlib.util.spec_from_file_location("count_documents", ROOT / "scripts" / "count_documents.py")
        count_documents = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(count_documents)
        flow = project_profile.load(ROOT / "projects")["louis-vision"]["axes"]["documents"]["flow"]
        said = "".join(f"STAGE {count_documents.stage_name(step, '형식_풀기')}: {right} of 9 {means}\nFAILS {count_documents.stage_name(step, '형식_풀기')}: {failed}\n"
                       for (step, (_, means)), right, failed in zip(count_documents.MEANS.items(), (9, 6), ("[]", '["INV-1 xlsx Quantity"]')))
        parts = evidence.results(said, flow)["형식 풀기"]["parts"]
        self.assertEqual([(part["passed"], part["total"]) for part in parts], [(9, 9), (6, 9)])
        self.assertEqual([count_documents.stage_name(step, None) for step in count_documents.MEANS], ["파일 읽기", "서류의 쌍"], "for logis-center nothing changes")

    def test_a_label_that_looks_like_an_address_has_to_stay(self):
        with tempfile.TemporaryDirectory() as folder:
            page, book = docs.to_clean(Path(folder))
            self.assertIn("<p>Data: 15/09/2026</p>", page.path.read_text(encoding="utf-8"))
            self.assertIn('name="P&amp;L" state="hidden"', zipfile.ZipFile(book.path).read("xl/workbook.xml").decode("utf-8"))
        kept, hidden, empty = "\n".join(line for line, stays in docs.LINES if stays), f"hidden sheet P&L: {docs.HIDDEN}", {"text": ""}
        self.assertTrue(all(docs.cleaned([{"text": kept}, empty]).values()))
        everything = docs.cleaned([{"text": "\n".join(line for line, _ in docs.LINES)}, {"text": docs.HIDDEN}])
        self.assertEqual([line for line, ok in everything.items() if ok], [line for line, stays in docs.LINES if stays], "what is dangerous or hidden was left")
        struck_out = docs.cleaned([{"text": kept.replace("Data: 15/09/2026", "[BLOCKED_UNSAFE_URI] 15/09/2026")}, empty])
        self.assertEqual([line for line, ok in struck_out.items() if not ok], ["Data: 15/09/2026"])
        self.assertIn(hidden, struck_out)
        self.assertFalse(any(docs.cleaned([empty, empty]).values()), "a page nobody could read has nothing right")

    def test_a_number_with_spaces_in_it_was_not_read(self):
        document = docs.Document("d2", "pdf", Path("d2.pdf"), [("Amount", "USD 1,264,925.93"), ("Issued", "19/04/2026")])
        steps = docs.follow(document, {"text": "Amount USD 1 ,2 6 4 ,9 2 5 .9 3 Issued 19/04/2026", "pairs": [{"label": "Amount", "value": "USD 1 ,2 6 4 ,9 2 5 .9 3"}]})
        self.assertEqual(steps["read"], {"Amount": False, "Issued": True})
        self.assertFalse(any(steps["pair"].values()))


class SavedPages(unittest.TestCase):
    def test_a_record_outside_of_paragraphs_and_tables_is_in_the_world(self):
        """The window let people choose html and mhtml files before anybody had asked what of them is read: nothing of a record laid out with labels or boxes."""
        with tempfile.TemporaryDirectory() as folder:
            pages = [document for document in docs.little_files(Path(folder)) if document.format.startswith("saved")]
            self.assertEqual(sorted(page.path.suffix for page in pages), [".html"] * 3 + [".mhtml"] * 2)
            plain = pages[0].path.read_text(encoding="utf-8")
            self.assertNotIn("<p", plain)
            packed = {page.name: page.path.read_bytes() for page in pages[3:]}
            self.assertTrue(all("배송".encode() not in body for body in packed.values()), "a reader that does not unpack sees nothing of it")


if __name__ == "__main__":
    unittest.main()
