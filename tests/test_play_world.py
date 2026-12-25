import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import play_world as world_of  # noqa: E402

APP = """import json, sys
for line in sys.stdin:
    ask = json.loads(line); result = {}
    if ask["cmd"] == "world_new":
        size = ask["args"]["size"]
    elif ask["cmd"] == "game_play":
        print("[PLAY LOOK] t5 blocks 3/4 mobs 1/2 ground 9/9\\n[PLAY LOOK] t9 blocks 1/1 mobs 0/0 ground 5/6\\n[PLAY] learned eyes, tick 9", file=sys.stderr, flush=True)
        result = {"eyes": "learned", "milestones_reached": 13 if size == 64 else 5, "ladder_len": 13, "truth_reads": 0, "agent": {"stop": None}}
    print(json.dumps({"id": ask["id"], "ok": True, "result": result}), flush=True)
    if ask["cmd"] == "cmd_shutdown": break
"""


class PlayWorldTests(unittest.TestCase):
    def games(self, plan):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "app.py").write_text(APP, encoding="utf-8")
            app = world_of.App.__new__(world_of.App)
            with open(Path(folder) / "log", "w", encoding="utf-8") as log:
                app.process = __import__("subprocess").Popen([sys.executable, str(Path(folder) / "app.py")], stdin=-1, stdout=-1, stderr=log, encoding="utf-8")
                app.number = 0
                games = list(world_of.play(app, plan, 100))
                app.close()
                app.process.stdin.close()
                app.process.stdout.close()
            return games, (Path(folder) / "log").read_text(encoding="utf-8")

    def test_every_kind_of_world_comes_equally_often(self):
        plan = world_of.worlds(10, 8)
        self.assertEqual([world["seed"] for world in plan], list(range(10, 18)))
        kinds = [(world["size"], world["terrain"]) for world in plan]
        self.assertEqual({kinds.count(kind) for kind in set(kinds)}, {2})
        self.assertEqual(len(set(kinds)), 4)

    def test_looks_and_rungs_are_counted_from_the_apps_own_words(self):
        games, log = self.games(world_of.worlds(1, 4))
        self.assertEqual(world_of.looks(log)[0], {"blocks": (4, 5), "mobs": (1, 2), "ground": (14, 15)})
        self.assertEqual(world_of.judge(games, log), {"blocks": (16, 20), "mobs": (4, 8), "ground": (56, 60), "rungs": (13 + 13 + 5 + 5 + 1, 53)})

    def test_the_first_world_is_walked_the_same_way_again(self):
        games, log = self.games(world_of.worlds(1, 2))
        self.assertEqual(([game.get("again", False) for game in games], games[0]["world"]), ([False, False, True], games[2]["world"]))
        self.assertEqual(world_of.judge(games, log)["rungs"], (27, 27))
        slow = log.replace("[PLAY LOOK] t5 ", "[PLAY LOOK] t35 ", 1)  # the first look after the start took its time
        failed = []
        self.assertEqual(world_of.judge(games, slow, failed)["rungs"], (26, 27))
        self.assertEqual(failed, ["the first world is walked in another way"])
        self.assertEqual(world_of.judge(games[:2], log)["rungs"], (26, 26), "a run from before nobody asked for it")

    def test_a_player_that_asked_the_world_or_could_not_play_reaches_nothing(self):
        games, log = self.games(world_of.worlds(1, 3))
        games[0]["reply"]["result"]["truth_reads"] = 2
        games[1]["reply"] = {"ok": False, "error": "no world"}
        failed = []
        self.assertEqual(world_of.judge(games, log, failed)["rungs"], (5 + 1, 39 + 1))
        self.assertEqual((len(failed), failed[0], failed[-1]), (34, "world 1 rung 1", "world 3 rung 13"))
        nobody = [{**game, "reply": {"ok": False, "error": "unknown command"}} for game in games]
        self.assertEqual(world_of.judge(nobody, "")["rungs"], (0, 40), "an app without this command loses the same rungs as one that plays badly")


if __name__ == "__main__":
    unittest.main()
