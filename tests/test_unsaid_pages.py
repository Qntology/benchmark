import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import unsaid_pages  # noqa: E402

PAGE = ('<html lang="de"><head><title>Laden</title></head><body class="admin"><header id="hd"><nav class="menu top"><a href="/navigation">Start</a></nav></header>'
        '<main class="page"><div role="grid" class="g"><div role="row">2 Hosen</div></div><label for="q">Suche</label><input id="q" value="class=1"></main>'
        '<div role="contentinfo">Impressum</div><footer>Berlin</footer></body></html>')


class UnsaidPages(unittest.TestCase):
    def test_no_box_says_what_it_is_and_every_text_stays(self):
        page = unsaid_pages.unsaid(PAGE)
        for name in ("header", "nav>", "main", "footer", "contentinfo", "menu", "page"):
            self.assertNotIn(name, page.replace("<head>", "").replace("/navigation", ""))
        for text in ("Laden", "Start", "2 Hosen", "Suche", "Impressum", "Berlin", 'href="/navigation"', 'value="class=1"', 'lang="de"', 'role="grid"', 'role="row"'):
            self.assertIn(text, page)
        self.assertEqual(page.count("<div"), page.count("</div>"))

    def test_the_same_name_becomes_the_same_made_up_name(self):
        page = unsaid_pages.unsaid('<nav class="a b"></nav><p class="b" id="q"></p><label for="q"></label>')
        first, second = page.split('class="')[1].split('"')[0].split()
        self.assertNotEqual(first, second)
        self.assertIn(f'<p class="{second}"', page)
        self.assertEqual(page.split('id="')[1].split('"')[0], page.split('for="')[1].split('"')[0])

    def test_the_new_plan_remembers_the_page_it_was_drawn_from(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / "a.html").write_text(PAGE, encoding="utf-8")
            (home / "plan.jsonl").write_text(json.dumps({"id": "a", "path": (home / "a.html").as_posix(), "truth_type": "order"}) + "\n", encoding="utf-8")
            self.assertEqual(unsaid_pages.write(home / "plan.jsonl", home / "out.jsonl", home / "pages"), 1)
            row = json.loads((home / "out.jsonl").read_text(encoding="utf-8"))
            self.assertEqual((row["id"], row["truth_type"], Path(row["drawn_from"])), ("a", "order", home / "a.html"))
            self.assertEqual(Path(row["path"]).read_text(encoding="utf-8"), unsaid_pages.unsaid(PAGE))


if __name__ == "__main__":
    unittest.main()
