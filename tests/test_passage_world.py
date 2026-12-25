import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import passage_world as world_of  # noqa: E402


class FakeApp:
    """Keeps what it is given except one passage, and finds the passages whose first word the question names."""

    def __init__(self):
        self.kept = []

    def call(self, command, **args):
        if command == "cmd_submit_evaluation":
            rude = args["text"].startswith("p1 ko")
            self.kept += [] if rude else [args["text"]]
            return {"ok": True, "result": {"status": "blocked" if rude else "queued"}}
        return {"ok": True, "result": [{"text": text} for text in self.kept if text.split()[0] == args["query"].split()[0]][:args["top_k"]]}


class PassageWorldTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for lang, file in world_of.FILES.items():
            rows = [{"link": f"https://a/{p}", "question_number": q, "flores_passage": f"p{p} {lang} text", "question": f"p{p} in {lang} {q}"} for p in range(40) for q in (1, 2)]
            if lang != "en":
                rows.reverse()  # the files are ordered differently
            (self.folder / f"{file}.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")

    def test_every_passage_belongs_to_one_part_in_all_languages(self):
        parts = {part: world_of.read(self.folder, part) for part in world_of.PARTS}
        self.assertEqual(sum(len(passages) for passages, _ in parts.values()), 40 * 12)
        for passages, questions in parts.values():
            self.assertEqual(set(Counter(name for name, _ in passages).values()), {12})
            for (name, lang), text in passages.items():
                self.assertEqual(text, f"p{name.split()[1]} {lang} text")
            self.assertEqual({question["passage"] for question in questions}, {name for name, _ in passages})
        self.assertGreater(len(parts["held-out"][0]), len(parts["explore"][0]))

    def test_the_app_answers_and_a_refused_passage_is_lost(self):
        part = world_of.part_of(1)
        passages, questions = world_of.read(self.folder, part)
        few = world_of.pick(questions, 1)
        self.assertEqual(set(Counter((q["passage"], q["lang"]) for q in few).values()), {1})
        answers = list(world_of.ask_app(FakeApp(), passages, few))
        self.assertEqual(answers[0]["stored"], len(passages) - 1)
        whole, first = world_of.scores(answers, "all"), world_of.scores(answers, "first")
        self.assertEqual({whole[a["case"]] for a in answers if a["passage"] == "passage 1"}, {11 / 12})
        self.assertEqual({whole[a["case"]] for a in answers if a["passage"] != "passage 1"} or {1.0}, {1.0})
        self.assertEqual(set(first.values()), {1.0})

    def test_what_the_vector_loses_is_not_the_loss_of_the_search(self):
        class Server:
            """Compared one by one, the Korean passages are never near. The archive of the app shows one passage less than are near."""
            def __init__(self, app):
                self.app, self.questions = app, []

            def nearest(self, asked, count):
                return [text for text in self.app.kept if text.split()[0] == asked and " ko " not in text][:count]

        class App(FakeApp):
            def call(self, command, **args):
                if command == "cmd_search_merged":
                    server.questions.append(args["query"].split()[0])
                    return {"ok": True, "result": {"matches": []}}
                reply = super().call(command, **args)
                return {"ok": True, "result": reply["result"][1:]} if command == "cmd_search_local" else reply

        passages, questions = world_of.read(self.folder, world_of.part_of(1))
        few, app = world_of.pick(questions, 1), App()
        server = Server(app)
        answers = list(world_of.ask_app(app, passages, few, server))
        legs = world_of.by_leg(answers)
        count = {leg: (sum(checks.values()), len(checks)) for leg, checks in legs.items()}
        self.assertEqual(count[world_of.LEGS[0]], (len(passages) - 1, len(passages)))
        self.assertIn("passage 1 ko was blocked", [name for name, ok in legs[world_of.LEGS[0]].items() if not ok])
        self.assertEqual(count[world_of.LEGS[1]], (11 * len(few), 12 * len(few)))
        self.assertEqual({name.rpartition(": ")[2] for name, ok in legs[world_of.LEGS[1]].items() if not ok}, {"ko"})
        right, total = count[world_of.LEGS[2]]
        self.assertEqual((total, 0 < total - right <= len(few)), (11 * len(few), True))
        self.assertFalse(any("http" in name for checks in legs.values() for name in checks), "the address of a case stays in the data")
        silent = FakeApp()
        with self.assertRaisesRegex(RuntimeError, "nobody knows the vector"):
            list(world_of.ask_app(silent, passages, few, Server(silent)))

    def test_an_app_that_takes_no_more_texts_ends_the_run(self):
        class Full(FakeApp):
            def call(self, command, **args):
                return {"ok": False, "error": "queue full"} if len(self.kept) == 5 else super().call(command, **args)

        passages, questions = world_of.read(self.folder, "explore")
        with self.assertRaisesRegex(RuntimeError, "after 5 passages.*queue full"):
            list(world_of.ask_app(Full(), passages, questions))


if __name__ == "__main__":
    unittest.main()
