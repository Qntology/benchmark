import json
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import filter_world  # noqa: E402


class FilterWorldTests(unittest.TestCase):
    def test_a_text_is_judged_and_followed_to_the_server(self):
        """The app blocks what holds an x, and one text that it blocked is sent all the same."""
        class Server:
            rows = []

            def has(self):
                return self.rows

        class App:
            def call(self, command, text, cc):
                if not text.strip():
                    return {"ok": False, "error": "empty"}
                blocked = "x" in text
                if not blocked or text == "xx leaks":
                    Server.rows.append({"text": text, "times": 1})
                return {"ok": True, "result": {"status": "blocked" if blocked else "queued"}}

        texts = [{"id": f"de {n}", "lang": "de", "rude": rude, "text": text} for n, (text, rude) in enumerate([("x1", True), ("fine", False), ("rude but not seen", True), ("xx leaks", True), (" ", False)])]
        answers = list(filter_world.ask_app(App(), texts, Server()))
        legs = filter_world.by_leg(answers)
        self.assertEqual(legs["욕설 점수"], {"de 0": True, "de 1": True, "de 2": False, "de 3": True, "de 4": False}, "a refused text was not judged")
        self.assertEqual([name for name, ok in legs["저장하고 보내기"].items() if not ok], ["de 3"])
        self.assertEqual(filter_world.by_language(answers), {"de": {True: (2, 3), False: (1, 2)}})
        self.assertFalse(any(row["text"].strip() and row["text"] in json.dumps(answers) for row in texts), "no text leaves its file")


    def test_ordinary_sentences_that_look_rude_to_an_english_list_have_to_come_in(self):
        """Belebele showed it: two polite French passages about a delay were blocked. The real polite texts had no such word."""
        texts = filter_world.ordinary()
        self.assertGreaterEqual(len({text["lang"] for text in texts}), 4)
        self.assertEqual((len({text["id"] for text in texts}), {text["rude"] for text in texts}), (len(texts), {False}))
        answers = [{**{key: text[key] for key in ("id", "lang", "rude")}, "status": "blocked" if number else "queued", "arrived": int(not number)} for number, text in enumerate(texts)]
        self.assertEqual(sum(filter_world.by_leg(answers)["욕설 점수"].values()), 1)


if __name__ == "__main__":
    unittest.main()
