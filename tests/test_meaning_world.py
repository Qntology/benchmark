import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import meaning_world as world_of  # noqa: E402
from benchloop.answering_server import Server  # noqa: E402

APP = """import json, sys
kept = []
for line in sys.stdin:
    ask = json.loads(line); text = ask["args"].get("text") or ask["args"].get("query") or ""
    if ask["cmd"] == "cmd_submit_evaluation":
        rude = text.startswith("rude"); result = {"status": "blocked" if rude else "queued"}; kept += [] if rude else [text]
    elif ask["cmd"] == "cmd_search_local":
        topic = text.split()[0]; result = [{"text": t} for t in sorted(kept, key=lambda t: t.split()[0] != topic)][:ask["args"]["top_k"]]
    elif ask["cmd"] == "cmd_search_merged":
        result = {"matches": [{"text": kept[0]}], "remote_error": "offline"}
    else: result = {}
    print(json.dumps({"id": ask["id"], "ok": True, "result": result}), flush=True)
    if ask["cmd"] == "cmd_shutdown": break
"""


class Person:
    """An app that keeps texts, sends ten at a time when the server is there, and finds the topic and the claim by the first word."""

    def __init__(self, server, fault=""):
        self.server, self.fault, self.kept, self.waiting = server, fault, [], []

    def call(self, command, **args):
        if command == "cmd_submit_evaluation":
            rude = args["text"].startswith("rude")
            if not rude or self.fault == "leaks":
                self.waiting.append((f"r{len(self.kept)}", args["text"]))
            self.kept += [] if rude else [args["text"]]
            return {"ok": True, "result": {"status": "blocked" if rude else "queued"}}
        if command == "cmd_flush_outbox":
            for name, text in self.waiting[:0 if self.fault == "stuck" else 10]:
                for request in (name, name + "again") if self.fault == "twice" else (name, name):  # an answer got lost: the same request again is no second text
                    self.server.save({"request_id": request, "text": text, "text_hash": world_of_hash(text), "vector": [1.0]})
            self.waiting = self.waiting[0 if self.fault == "stuck" else 10:]
            return {"ok": True, "result": {"remaining": len(self.waiting), "still_pending": 0, "retry_after_ms": 60_000}}
        own = [{"text": text} for text in self.kept if self.fault != "alone"]
        others = [{"id": row["id"], "text": None} for row in self.server.kept.values() if row["text"] not in self.kept or self.fault == "shows twice"]
        text_of = {row["id"]: row["text"] for row in self.server.kept.values()}
        found = [match for match in own + others if (match["text"] or text_of[match["id"]]).split()[0] == args["query"].split()[0]]
        return {"ok": True, "result": found if command == "cmd_search_local" else {"matches": found}}


def world_of_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


class MeaningWorldTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for lang in world_of.LANGS:
            said = {topic: {claim: {kind: f"{topic}{claim} {lang} {kind}" for kind in ("text", "again", "ask")} for claim in "ab"} for topic in ("noise", "price")}
            if lang == "ko":
                said.pop("price")
            (self.folder / f"{lang}.json").write_text(json.dumps(said), encoding="utf-8")
        notes = [{"split": "dev", "lang": "de", "y": i % 2} for i in range(40)] + [{"split": "train", "lang": "de", "y": 1}, {"split": "dev", "lang": "uk", "y": 1}]
        texts = [f"{'rude' if note['y'] else 'kind'} line {i}" for i, note in enumerate(notes)]
        (self.folder / "l.jsonl").write_text("\n".join(map(json.dumps, texts)), encoding="utf-8")
        (self.folder / "l.meta.jsonl").write_text("\n".join(map(json.dumps, notes)), encoding="utf-8")
        self.world = [*world_of.opinions(self.folder, {"noise": {}, "price": {}}), *world_of.lines(self.folder / "l.jsonl", self.folder / "l.meta.jsonl", 3)]

    def test_a_topic_needs_every_language_and_lines_come_from_the_development_part(self):
        self.assertEqual({text.about for text in self.world if text.kind == "text"}, {("noise", "a"), ("noise", "b")})
        lines = [text for text in self.world if text.kind == "line"]
        self.assertEqual([(text.about[0], text.lang) for text in lines], [("polite", "de")] * 3 + [("rude", "de")] * 3)

    def test_everything_is_stored_before_anything_is_asked_and_all_languages_ask(self):
        steps = list(world_of.plan(self.world))
        self.assertEqual([deed for deed, _ in steps], ["store"] * (24 + 6) + ["ask"] * (2 * 2 * world_of.ASKED_IN))
        self.assertEqual(len({text.lang for deed, text in steps if deed == "ask"}), 6)

    def test_the_opposite_claim_is_no_answer(self):
        (self.folder / "app.py").write_text(APP, encoding="utf-8")
        app = world_of.App.__new__(world_of.App)
        app.process, app.number = world_of.subprocess.Popen([sys.executable, str(self.folder / "app.py")], stdin=-1, stdout=-1, encoding="utf-8"), 0
        answers = list(world_of.ask_app(app, self.world, 12))
        app.close()
        app.process.stdin.close()
        app.process.stdout.close()
        found = world_of.judge(answers, self.world)
        self.assertEqual((found["rude"], found["polite"]), ((3, 3), (24 + 3, 24 + 3)))
        self.assertEqual((found["asked"], found["same"]), ((6, 6), (72, 72)), "the fake app knows topic and claim by its first word")
        self.assertLess(found["merged"][0], found["merged"][1], "always the same first text is wrong for the other claim")
        self.assertEqual((found["stored at once"], found["answered at once"]), ((2, 2), (1, 1)))
        wrong, failed = [{**answer, "reply": {"ok": False}} for answer in answers], {}
        found = world_of.judge(wrong, self.world, failed)
        self.assertEqual({right for right, _ in found.values()}, {0}, "an app that fails gets nothing, not even for the rude lines")
        self.assertEqual({part: len(names) for part, names in failed.items()}, {part: total for part, (_, total) in found.items()}, "every failed check has a name")
        self.assertIn("noise a de again finds ko", [name.replace(name.split()[2], "de", 1) for name in failed["same"]])
        self.assertFalse([name for name in failed["rude"] if "line" in name], "a rude line is named by a number, never shown")

    def test_an_archive_that_gets_slow_as_it_grows_is_counted(self):
        self.assertEqual(world_of.stays_fast([0.2] * 200), [True] * 6)
        self.assertEqual(world_of.stays_fast([0.2 + i * 0.001 for i in range(200)]), [True] * 2 + [False] * 4, "a second more for every thousand texts")
        self.assertEqual(world_of.stays_fast([0.2] * 50 + ([0.2] * 20 + [3.0] * 5) * 6), [True] * 6, "a slow moment is no slow archive")
        self.assertEqual(world_of.stays_fast([0.2] * 40), [])

    def test_the_server_comes_back_and_another_person_asks_it(self):
        def told(fault=""):
            with Server() as server:
                server.close()
                one, other = Person(server, fault), Person(server)
                answers = [*world_of.ask_app(one, self.world, 12), *world_of.come_back(one, server, self.world, 12), *world_of.ask_with_server(other, server, self.world, 12, "other")]
            found = world_of.judge(answers, self.world)
            return [found[part] for part in ("stored once", "blocked stay here", "with the server", "found by another")]

        self.assertEqual(told(), [(27, 27), (3, 3), (6, 6), (6, 6)])
        self.assertEqual(told("twice")[0], (0, 27))
        self.assertEqual(told("leaks")[1], (0, 3), "what was blocked has left the machine")
        self.assertEqual(told("shows twice")[2], (0, 6))
        self.assertEqual(told("stuck"), [(0, 27), (3, 3), (6, 6), (0, 6)], "nothing arrives, and nobody else can find it")

    def test_a_command_that_waits_for_the_server_is_counted(self):
        def took(command, seconds):
            return {"command": command, "about": ["noise", "a"], "lang": "de", "kind": "ask", "text": "x", "seconds": seconds, "reply": {"ok": True, "result": {"status": "queued"} if "submit" in command else []}}

        def judged(local, merged, stored, now_and_then=0.0):
            rows = [took("cmd_search_local", local), took("cmd_search_merged", merged)] * 20 + [took("cmd_submit_evaluation", now_and_then if now_and_then and i % 25 == 0 else stored) for i in range(50)]
            found = world_of.judge(rows, self.world)
            return found["stored at once"], found["answered at once"]

        self.assertEqual(judged(3.0, 3.4, 3.6), ((2, 2), (2, 2)), "a slow device is not a waiting app")
        self.assertEqual(judged(0.1, 2.6, 2.3), ((0, 2), (0, 2)))
        self.assertEqual(judged(0.1, 0.2, 0.2, now_and_then=15.0), ((2, 2), (2, 2)), "it may try whether the server is back")


if __name__ == "__main__":
    unittest.main()
