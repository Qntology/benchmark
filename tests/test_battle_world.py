import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import battle_world  # noqa: E402

LOOKS = "[BATTLE LOOK] t60 signs 6/6 people 1/2 things 0/1 open 30/32 sounds 2/2\n[BATTLE LOOK] t120 signs 5/6 people 0/0 things 1/1 open 0/0 sounds 0/3 shooters 1/2\n"
GAME = LOOKS + "[BATTLE] none senses, step 900, 2 acts, runs 3/5, place 12, 1 kills, 7 points\n[BATTLE TIME] in time 3/4, eyes 1.0 2.0 ms (4)\n"


class FakeApp:
    def __init__(self):
        self.asked = []

    def call(self, command, **args):
        self.asked.append((command, args))
        if command == "battle_drill":
            passed = args["level"] != "high"
            return {"ok": True, "result": {"told": bool(args.get("told")), "end": {"passed": passed, "how": "so"}}}
        end = {"points": 7, "kills": 1, "place": 12, "armed": True, "died_of": "shot"}
        return {"ok": True, "result": {} if command == "world_new" else {"senses": "none", "told": bool(args.get("told")), "over": True, "result": end}}


class BattleWorldTests(unittest.TestCase):
    def test_a_submachine_gun_with_a_high_power_sight_is_named(self):
        good = "[BATTLE FIT] t60 0:6,1,1,1,1 1:5,2,0,1,0 2:2,3,1,2,1 3:6,2,0,1,1\n[BATTLE FIT] t120 \n"
        self.assertEqual(battle_world.misfits(good), [])
        wrong = good + "[BATTLE FIT] t180 2:5,0,0,0,0 1:6,0,0,0,0\n[BATTLE FIT] t240 2:5,0,0,0,0\n"
        self.assertEqual(battle_world.misfits(wrong), ["7.62x39 rifle with sight 6, first at step 180", "submachine gun with sight 5, first at step 180"])
        self.assertEqual(battle_world.misfits("ISLAND WITH official-parts\n" + wrong), [])
        self.assertIn("official-parts", battle_world.ISLAND_WORDS)

    def games(self, count=2, told=()):
        app = FakeApp()
        return list(battle_world.play(app, battle_world.matches(5, count), told)), app

    def test_every_seed_is_played_once_and_the_first_again(self):
        games, app = self.games()
        self.assertEqual([game["world"]["seed"] for game in games], [5, 6, 5])
        self.assertEqual([command for command, _ in app.asked], ["world_new", "battle_play"] * 3)
        self.assertNotIn("told", app.asked[1][1])

    def test_senses_runs_and_places_are_counted_from_the_apps_own_words(self):
        games, _ = self.games()
        self.assertEqual(battle_world.judge(games, GAME * 3),
                         {"begins": (0, 0), "signs": (22, 24), "people": (2, 4), "things": (2, 4), "open": (60, 64), "sounds": (4, 10), "shooters": (2, 4), "time": (6, 8), "runs": (6, 10), "places": (13, 21)})

    def test_a_game_that_does_not_wait_is_asked_for_by_name(self):
        app = FakeApp()
        list(battle_world.play(app, battle_world.matches(5, 1), setting="realtime", pace={"always": 33, "eyes": 9, "ear": 1}))
        self.assertEqual((app.asked[1][1]["setting"], app.asked[1][1]["pace"]["eyes"]), ("realtime", 9))

    def test_a_beginning_is_counted_only_where_there_is_a_plane(self):
        end = {"landed_s": 131.0, "landed_from_house_m": 40.0, "rifle_s": 180.0}
        answer = {"reply": {"ok": True, "result": {"rules": "official_like", "result": end}}}
        self.assertEqual(battle_world.begins(answer), (2, 3, ["beside a house"]))
        self.assertEqual(battle_world.begins({"rules": "official_like", "reply": {"ok": False}})[:2], (0, 3), "not played: nothing of it was done")
        self.assertEqual(battle_world.begins({"reply": {"ok": True, "result": {"result": end}}}), (0, 0, []))
        for rules in battle_world.RULES[1:]:
            self.assertEqual(battle_world.begins({"reply": {"ok": True, "result": {"rules": rules, "result": end}}})[:2], (2, 3), rules)

    def test_what_the_island_offers_and_nobody_uses_is_said(self):
        end = {"landed_s": 131.0, "landed_from_house_m": 4.0, "rifle_s": 180.0, "flight_s": 54.0, "flight_map_open_s": 54.0}
        answer = {"reply": {"ok": True, "result": {"rules": "official_close", "result": end}}}
        self.assertEqual(battle_world.begins(answer), (3, 4, ["the map shut for most of the way down"]))
        end["flight_map_open_s"] = 2.0
        self.assertEqual(battle_world.begins(answer), (4, 4, []))
        games = [{"reply": {"ok": True, "result": {"result": {"doors_opened": k % 2, "vaults": 0, "points": 0, "kills": 0, "survival_s": 9.0}}}} for k in range(8)]
        self.assertEqual(battle_world.used(games), {"doors_opened": 4, "vaults": 0})
        self.assertEqual(battle_world.judge(games, "")["runs"], (1, 2), "windows were there for days and never climbed through")
        self.assertEqual(battle_world.judge(games[:3], "")["runs"], (0, 0), "too few matches to say it")
        del games[0]["reply"]["result"]["result"]["vaults"]
        self.assertEqual(battle_world.used(games), {"doors_opened": 4}, "an app that does not say it is not asked")

    def test_a_check_that_only_the_newer_program_can_be_asked_is_no_loss(self):
        end = {"landed_s": 131.0, "landed_from_house_m": 4.0, "rifle_s": 180.0}
        match = lambda **more: {"reply": {"ok": True, "result": {"rules": "official_like", "result": {**end, **more}}}}
        old, new = [match()], [match(flight_s=54.0, flight_map_open_s=54.0, vaults=0)]
        self.assertEqual((battle_world.begins(old[0])[:2], battle_world.begins(new[0])[:2]), ((3, 3), (3, 4)))
        same, dumb = battle_world.alike(new, old)
        self.assertEqual((battle_world.begins(same[0])[:2], dumb), ((3, 3), ["flight_s", "flight_map_open_s", "vaults"]))
        self.assertEqual(battle_world.begins(new[0])[1], 4, "what was given stays as it was")
        self.assertEqual(battle_world.alike(new, new), (new, []))

    def test_a_player_that_does_not_know_where_it_is_is_named(self):
        line = "[BATTLE AREAS] t{} worst 0/1 elsewhere 0/3 empty 0/7 off {} m\n"
        log = line.format(300, 150.0) + "".join(line.format(1900 + k, 480.0 if k % 2 else 1.5) for k in range(10))
        self.assertEqual(battle_world.lost(log), (5, 10, 480.0), "in the air nobody asks; on land every other time")
        self.assertEqual(battle_world.lost("ready\n"), (0, 0, 0.0))

    def test_two_players_are_compared_on_one_island(self):
        plain, soft = "ready\n", "ISLAND WITH no-lean night\nready\n"
        self.assertEqual(battle_world.another_island(soft, plain), ["night", "no-lean"], "the bots did not lean there either")
        self.assertEqual(battle_world.another_island(soft, soft), [])
        self.assertEqual(battle_world.another_island(plain, plain), [])
        self.assertNotIn("no-leans-out", battle_world.ISLAND_WORDS, "that is the player's own way to fight")

    def test_a_key_that_the_island_takes_and_does_nothing_with_is_named(self):
        games = [{"reply": {"ok": True, "result": {"result": {"leaned_s": 0.0}}}} for _ in range(battle_world.USED_IN)]
        self.assertEqual(battle_world.used(games), {"leaned_s": 0.0})
        self.assertEqual(battle_world.judge(games, "")["runs"], (0, 1), "q and e were taken for days, and nobody leaned")

    def test_the_rules_of_the_official_game_are_asked_for_by_name(self):
        app = FakeApp()
        list(battle_world.play(app, battle_world.matches(5, 1), bots="", rules="official_like"))
        self.assertEqual((app.asked[1][1]["rules"], "bots" in app.asked[1][1]), ("official_like", False))

    def test_levels_of_bots_on_one_island_are_one_witness(self):
        games, _ = self.games()
        for game, bots in zip(games, ("low", "high", "low")):
            game["reply"]["result"].update(told=[], bots=bots, setting="realtime")
        found, groups = battle_world.scores([*games, {"world": {"seed": 5}, "reply": {"ok": True, "result": {"bots": "high", "setting": "realtime", "over": False}}}])
        self.assertEqual(found, {"match 5 island low realtime": 7 / 109, "match 6 island high realtime": 7 / 109, "match 5 island high realtime": 0.0})
        self.assertEqual(sorted(groups.values()), ["5", "5", "6"])
        with self.assertRaisesRegex(ValueError, "told the truth"):
            battle_world.scores(self.games(told=["people"])[0])

    def test_two_maps_of_one_seed_are_two_worlds(self):
        games, _ = self.games(count=1)
        for game, ground in zip(games, ("archipelago", None)):
            game.pop("again", None)
            game["reply"]["result"].update(told=[], bots="high", setting="realtime", **({"map": ground} if ground else {}))
        found, groups = battle_world.scores(games)
        self.assertEqual(sorted(found), ["match 5 island high realtime", "match 5 island high realtime archipelago"])
        self.assertEqual(sorted(groups.values()), ["5", "archipelago 5"])

    def test_a_rifle_forgotten_empty_is_a_check_that_fails(self):
        games, _ = self.games()
        for game, empty in zip(games, (705.0, 12.0, 705.0)):
            game["reply"]["result"]["result"] = {**game["reply"]["result"]["result"], "empty_s": empty, "survival_s": 1248.0}
        failed = []
        self.assertEqual(battle_world.judge(games, GAME * 3, failed)["places"], (14, 23))
        self.assertEqual([name for name in failed if "empty" in name], ["match 5: an empty rifle for 705 s"])
        games[1]["reply"]["result"]["told"] = True
        self.assertEqual(battle_world.loaded(games[1]), (0, 1), "told the truth it earns nothing")

    def test_a_player_caught_for_minutes_is_named_and_not_lost_in_the_mean(self):
        games, _ = self.games()
        before = battle_world.judge(games, GAME * 3)["runs"]
        for game, stuck in zip(games, (539.0, 12.0, 539.0)):
            game["reply"]["result"]["result"] = {**game["reply"]["result"]["result"], "stuck_s": stuck}
        failed = []
        self.assertEqual(battle_world.judge(games, GAME * 3, failed)["runs"], (before[0] + 1, before[1] + 2))
        self.assertEqual([name for name in failed if "caught" in name], ["match 5: caught for 539 s"])
        same, dumb = battle_world.alike(games, self.games()[0])
        self.assertEqual((battle_world.judge(same, GAME * 3)["runs"], dumb), (before, ["stuck_s"]))

    def test_the_compass_is_counted_by_itself(self):
        said = GAME.replace("signs 6/6 people 1/2 things 0/1 open 30/32 sounds 2/2", "signs 6/6 people 1/2 things 0/1 open 30/32 sounds 2/2 shooters 0/0 heading 1/1 compass 0/1").replace("shooters 1/2", "shooters 1/2 heading 0/1 compass 0/1")
        self.assertEqual(battle_world.games(said)[0]["heading"], (1, 2))
        self.assertEqual(battle_world.games(said)[0]["compass"], (0, 2), "misread, though the player knew better")
        self.assertNotIn("heading", battle_world.games(GAME)[0], "an older app does not say it")

    def test_a_match_that_was_not_played_counts_in_the_mean(self):
        games, _ = self.games()
        games[1]["reply"] = {"ok": False, "error": "no"}
        self.assertEqual(battle_world.mean_points(games), 3.5)

    def test_a_sense_that_failed_is_heard(self):
        self.assertEqual(battle_world.broken(GAME + "[ISLAND EYES] the picture could not be read: x\n"), ["[ISLAND EYES] the picture could not be read: x"])

    def test_the_bots_play_as_well_as_it_was_asked(self):
        app = FakeApp()
        list(battle_world.play(app, battle_world.matches(5, 1), bots="high"))
        self.assertEqual({args["bots"] for command, args in app.asked if command == "battle_play"}, {"high"})

    def test_every_drill_is_tried_at_every_level_on_the_same_seeds(self):
        trials = list(battle_world.drill(FakeApp(), 9, 2))
        self.assertEqual(len(trials), len(battle_world.DRILLS) * 3 * 2 + 1)
        failed = []
        found = battle_world.judge_drills(trials, failed)
        self.assertEqual((found["duel", "low"], found["duel", "high"], found["again", ""]), ((2, 2), (0, 2), (1, 1)))
        self.assertIn("source high 9", failed)

    def test_a_drill_told_the_truth_or_not_tried_is_not_passed(self):
        told = list(battle_world.drill(FakeApp(), 9, 1, ["sounds"]))
        self.assertEqual(battle_world.judge_drills(told)["duel", "low"], (0, 1))
        for trial in told:
            trial["reply"] = {"ok": False, "error": "unknown command"}
        self.assertEqual(battle_world.judge_drills(told)["zone", "middle"], (0, 1))

    def test_a_first_match_that_goes_another_way_is_named(self):
        games, _ = self.games()
        failed = []
        self.assertEqual(battle_world.judge(games, GAME.replace("t60", "t61") + GAME * 2, failed)["places"], (12, 21))
        self.assertEqual(failed[0], "the first match goes another way")

    def test_every_point_that_was_not_earned_has_a_name(self):
        games, _ = self.games(1)
        games[0]["reply"]["result"]["bots"] = "high"
        failed = []
        right, total = battle_world.judge(games, GAME * 2, failed)["places"]
        self.assertEqual(len(failed), total - right)
        self.assertEqual(failed[0], "match 5 high: point 7 for the place")

    def test_told_the_truth_or_not_played_to_its_end_a_match_earns_nothing(self):
        told, _ = self.games(1, ["people"])
        self.assertEqual(battle_world.judge(told, GAME * 2)["places"], (1, 11))
        games, _ = self.games(1)
        games[0]["reply"]["result"]["over"] = False
        failed = []
        self.assertEqual(battle_world.judge(games, GAME * 2, failed)["places"], (1, 11))
        self.assertEqual((len(failed), failed[0]), (10, "match 5: point 1 for the place"))
        nobody = [{**game, "reply": {"ok": False, "error": "unknown command"}} for game in games]
        self.assertEqual(battle_world.judge(nobody, "")["places"], (0, 11))


if __name__ == "__main__":
    unittest.main()
