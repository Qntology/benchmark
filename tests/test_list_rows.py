import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import list_rows  # noqa: E402

RECORDS = {"A-1": ["A-1", "Mug", "$48"], "A-10": ["A-10", "Cup", "$7"]}


class ListRowsTests(unittest.TestCase):
    def judged(self, *rows):
        found = list_rows.judge(RECORDS, rows)
        return [number for number, right in found["right"].items() if right], found["strays"]

    def test_every_record_needs_one_row_of_its_own(self):
        self.assertEqual(self.judged("A-1 Mug $ 48", "A-10 Cup $7"), (["A-1", "A-10"], 0))
        self.assertEqual(self.judged("No Item Total", "A-1 Mug $48", "A-10 Cup $7"), (["A-1", "A-10"], 1), "the header is a row that is no record")
        self.assertEqual(self.judged("A-1", "Mug", "$48", "A-10", "Cup", "$7"), ([], 4), "a cell is no row")
        self.assertEqual(self.judged("A-1 Mug $48 A-10 Cup $7"), ([], 0), "two records in one row are none")
        self.assertEqual(self.judged("A-1 Mug $48", "A-1 Mug $48"), ([], 0), "the same record twice")
        self.assertEqual(self.judged(), ([], 0))
        self.assertEqual(self.judged("2 A-1 머그 Mug $48", "A-10 펫 빗 Cup $7"), (["A-1", "A-10"], 0))

    def test_the_rows_come_from_the_log_of_the_app(self):
        log = "  📦 [LIST ROWS] 2건 | [\"A-1 Mug [new] $48\",\"A-10 Cup $7\"]\nTarget Selector configured as: 'td'"
        self.assertEqual(list_rows.rows_in(log, "<td>x</td>"), ["A-1 Mug [new] $48", "A-10 Cup $7"])
        self.assertEqual(list_rows.rows_in("nothing was decided", "<td>x</td>"), [])

    def test_an_older_app_names_only_its_selector(self):
        page = ("<div class='tabs'><a class='tab on'>All</a></div><table id='t' class='list big'><thead><tr><th>No<th>Item</tr></thead><tbody><tr class='r0'><td rowspan='2'>A-1</td><td>Mug<br>new</td></tr>"
                "<tr class='r0'><td>$48</td></tr><tr class='r1'><td rowspan='2'>A-10</td><td>Cup</td></tr><tr class='r1'><td>$7</td></tr></tbody></table>")
        page = page.replace("<th>No<th>Item", "<th>No</th><th>Item</th>")

        def rows(selector):
            return [" ".join(row.split()) for row in list_rows.rows_in(f"[Scheduler] Target Selector configured as: '{selector}'", page)]

        self.assertEqual(rows("table#t.list tr.r0, table#t.list tr.r1"), ["A-1 Mug new $48", "A-10 Cup $7"], "a cell over two rows ties them together")
        self.assertEqual(rows("table tr")[0], "No Item")
        self.assertEqual(rows("div.tabs a.tab"), ["All"])
        self.assertEqual(rows("div.other a"), [])
        with self.assertRaises(ValueError):
            rows("tr:nth-child(2)")


if __name__ == "__main__":
    unittest.main()
