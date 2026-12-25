import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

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

    def test_a_number_with_spaces_in_it_was_not_read(self):
        document = docs.Document("d2", "pdf", Path("d2.pdf"), [("Amount", "USD 1,264,925.93"), ("Issued", "19/04/2026")])
        steps = docs.follow(document, {"text": "Amount USD 1 ,2 6 4 ,9 2 5 .9 3 Issued 19/04/2026", "pairs": [{"label": "Amount", "value": "USD 1 ,2 6 4 ,9 2 5 .9 3"}]})
        self.assertEqual(steps["read"], {"Amount": False, "Issued": True})
        self.assertFalse(any(steps["pair"].values()))


if __name__ == "__main__":
    unittest.main()
