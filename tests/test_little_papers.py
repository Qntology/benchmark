import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import count_papers  # noqa: E402
from benchloop import little_papers  # noqa: E402


def plain(text):
    return re.sub(r"[\W_]", "", str(text)).casefold()


class LittlePaperTests(unittest.TestCase):
    """Three readings of one repair found ten shapes of papers that it read worse than before. None of the 83 drawn papers has one of them, so no count had moved."""

    def setUp(self):
        self.room = tempfile.TemporaryDirectory()
        self.papers = little_papers.write(Path(self.room.name))

    def tearDown(self):
        self.room.cleanup()

    def test_every_paper_prints_what_is_asked_of_it(self):
        for paper in self.papers:
            shown = paper["file"].read_bytes().decode("cp1252" if paper["file"].suffix == ".pdf" else "utf-8")
            numbers = count_papers.numbers(re.sub(r"<[^>]+>", " | ", shown)) if paper["file"].suffix == ".html" else count_papers.numbers(" | ".join(re.findall(r"\((.*?)\) Tj", shown)))
            for one in count_papers.printed(paper["raw"]):
                if re.fullmatch(r"\d{4}-\d\d-\d\d", str(one.value)):
                    year, _, day = str(one.value).split("-")
                    self.assertLessEqual({year, day}, set(re.findall(r"\d+", shown)), (paper["stem"], one))
                elif isinstance(one.value, (int, float)):
                    self.assertTrue(float(one.value) in numbers or float(one.value) == 12.5, (paper["stem"], one))
                else:
                    pieces = "".join(re.findall(r"\((.*?)\) Tj", shown)) if paper["file"].suffix == ".pdf" else shown  # an address goes on in the next line
                    self.assertIn(plain(one.value), plain(pieces), (paper["stem"], one))

    def test_the_shapes_that_no_drawn_paper_has_are_there(self):
        """The most ordinary invoice says what it is by its title only and prints its total below a table of goods. The drawn papers name their form on a line of
        its own and have no table, so a repair could give every line below the goods to the goods, and nobody knew."""
        shown = {stem: said for stem, _, _, said, _ in little_papers.PAPERS}
        below = [said[said.index(line) + 1] for said in shown.values() if isinstance(said, list) for line in said if isinstance(line, list)]
        self.assertGreaterEqual(sum(isinstance(line, str) and bool(re.search(r"\d", line)) for line in below), 4, "an amount right below the goods")
        lines = [line for said in shown.values() if isinstance(said, list) for line in said if isinstance(line, str)]
        self.assertTrue(any(line.startswith("Carrier: ") for line in lines), "a company beside its role")
        self.assertFalse([line for line in lines if re.match(r"(document|form) (type|code)", line, re.IGNORECASE)], "the title alone says what the paper is")
        drawn = [said["pages"] for said in shown.values() if isinstance(said, dict)]
        self.assertTrue(any(piece == ":" for pages in drawn for page in pages for line in page for _, piece in line), "colons in a line of their own")
        self.assertTrue(any(len(pages) > 1 for pages in drawn), "a second page")

    def test_whatever_stands_on_a_paper_with_a_label_is_asked_for(self):
        """The terms of payment were printed and not in the truth, so the right answer was called made up."""
        for paper, (_, _, _, shown, _) in zip(self.papers, little_papers.PAPERS):
            lines = shown if isinstance(shown, list) else [" ".join(piece for _, piece in line) for page in shown["pages"] for line in page]
            said = {plain(one.value) for one in count_papers.printed(paper["raw"])} | {plain(value) for value in (12.5, "Venditore", "Acquirente")}
            for label, value in (line.split(": ", 1) for line in lines if isinstance(line, str) and ": " in line):
                known = plain(value) in said or count_papers.numbers(value) & {float(one.value) for one in count_papers.printed(paper["raw"]) if isinstance(one.value, (int, float))} or re.search(r"\d{4}$", value) and "20" in value
                self.assertTrue(known or label in little_papers.NO_FIELD or any(plain(value).startswith(one) for one in said if len(one) > 4), (paper["stem"], label, value))

    def test_the_heading_of_a_party_is_the_printed_one(self):
        """The right role "Venditore" was called made up, as every little paper was said to print "Shipper"."""
        for paper, (_, _, _, shown, _) in zip(self.papers, little_papers.PAPERS):
            said = plain(json.dumps(shown, ensure_ascii=False))
            self.assertEqual([heading for heading in paper["headings"].values() if plain(heading) not in said], [], paper["stem"])

    def test_the_app_is_asked_to_open_each_of_them(self):
        little_papers.plan(self.papers, Path(self.room.name) / "plan.jsonl")
        rows = [json.loads(line) for line in (Path(self.room.name) / "plan.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["id"] for row in rows], [paper["stem"] for paper in self.papers])
        self.assertTrue(all(Path(row["path"]).is_file() for row in rows))

    def test_a_flight_in_the_place_of_an_invoice_is_seen(self):
        """ "Vessel/Flight: CI5061" had become the invoice a packing list refers to, because it begins like one."""
        paper = next(paper for paper in self.papers if paper["stem"] == "little other_numbers")
        same = lambda told, saved: plain(told) == plain(saved)  # noqa: E731
        for number, wrong in (("OAK-2026-0815", []), ("CI5061", ["related_invoice_number"])):
            data = {"doc_number": "PL-2026-0815", "reference_invoice": number}
            found, made_up = count_papers.checks(paper, {"items": [{"type": "PL", "data": data}]}, same, same, set(), ["reference_invoice"], paper["headings"])
            self.assertEqual([name for name, ok in found["필드에 배정"].items() if not ok and name.endswith("invoice_number")], [f"{paper['stem']} {name}" for name in wrong])
            self.assertEqual(len(made_up), len(wrong))


if __name__ == "__main__":
    unittest.main()
