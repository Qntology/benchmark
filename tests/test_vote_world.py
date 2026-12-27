import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import vote_world as world_of  # noqa: E402


class VoteWorldTests(unittest.TestCase):
    def setUp(self):
        self.world = world_of.world(3)

    def told(self, change=None):
        """Verdicts as the judge gives them who knows everything."""
        out = {}
        for name, likely in world_of.knowing(self.world).items():
            own = world_of.counted(self.world)[name].values()
            out[name] = {"up": sum(v.value > 0 for v in own), "down": sum(v.value < 0 for v in own), "value": likely["good"] - likely["bad"], "tier": world_of.TIER[max(likely, key=lambda of: likely[of])]}
        return {name: change(said) if change else said for name, said in out.items()}

    def test_the_same_seed_is_the_same_world_and_every_place_has_all_kinds(self):
        again = world_of.world(3)
        self.assertEqual((self.world.votes, self.world.evaluations), (again.votes, again.evaluations))
        self.assertNotEqual(self.world.votes, world_of.world(4).votes)
        kinds = Counter((e.place, e.worth) for e in self.world.evaluations)
        self.assertEqual({kinds[place, worth] for place in world_of.MOODS for worth in ("good", "bad")}, {5})
        self.assertGreater(max(Counter(v.voter for v in self.world.votes).values()), 60, "one person votes more than others")

    def test_the_last_vote_of_everybody_counts_but_not_of_writers_and_guests(self):
        world = world_of.World({"a": "fair", "b": "fair"}, [world_of.Evaluation("e", "tools.example", "a", 0, "good", "good", 0)],
                               [world_of.Vote(1, "a", "e", 1), world_of.Vote(2, "b", "e", 1), world_of.Vote(3, "b", "e", -1), world_of.Vote(4, "", "e", 1)])
        self.assertEqual({name: vote.value for name, vote in world_of.counted(world)["e"].items()}, {"b": -1})

    def test_only_what_the_votes_say_clearly_is_asked_for(self):
        found = world_of.judge(self.world, self.told())
        self.assertTrue(all(right == total > 0 for right, total in found.values()), found)
        self.assertLess(found["tier"][1], len(self.world.evaluations) / 2, "most of these few votes do not speak clearly")

    def test_a_server_that_turns_everything_round_is_found(self):
        turned = {"premium": "discount", "discount": "premium", "neutral": "neutral"}
        found = world_of.judge(self.world, self.told(lambda said: {**said, "value": -said["value"], "tier": turned[said["tier"]], "up": said["up"] + 1}))
        self.assertEqual((found["votes"][0], found["better"][0], found["opposite"][0]), (0, 0, 0))
        failed = {}
        nothing = world_of.judge(self.world, {}, failed)
        self.assertEqual((nothing["better"][0], nothing["tier"][0]), (0, 0))
        self.assertEqual({part: len(names) for part, names in failed.items()}, {part: total - right for part, (right, total) in nothing.items() if total > right}, "every failed check has a name")
        self.assertTrue(all(len(set(names)) == len(names) for names in failed.values()), "and no two have the same")

    def test_the_floor_of_the_server_is_no_mistake_if_the_rank_points_the_right_way(self):
        def held(sign):
            side = {"premium": sign, "discount": -sign, "neutral": 0}
            return world_of.judge(self.world, self.told(lambda said: {**said, "tier": "neutral", "reasons": ["floor"], "rank": side[said["tier"]] * 0.7}))["tier"]
        self.assertEqual(held(1)[0], held(1)[1])
        self.assertLess(held(-1)[0], held(-1)[1])

    def test_the_score_is_how_likely_a_verdict_is_right(self):
        known, best = world_of.knowing(self.world), world_of.scores(self.world, self.told())
        self.assertTrue(all(value == max(known[name].values()) for name, value in best.items()))
        neutral = world_of.scores(self.world, self.told(lambda said: {"tier": "neutral"}))
        self.assertTrue(all(value == known[name]["ordinary"] for name, value in neutral.items()))
        self.assertLess(sum(neutral.values()), sum(best.values()))
        self.assertEqual(set(world_of.scores(self.world, {}).values()), {0.0}, "no verdict is worth nothing")

    def test_the_judge_knows_how_many_are_ordinary_in_each_kind_of_world(self):
        self.assertEqual(world_of.world(3).votes, world_of.world(3, kind="usual").votes, "the worlds from before are still the same")
        for kind, shares in world_of.KINDS.items():
            self.world = world_of.world(3, kind=kind)
            kinds = Counter((e.place, e.worth) for e in self.world.evaluations)
            self.assertEqual({(place, worth): kinds[place, worth] for place in world_of.MOODS for worth in shares}, {(place, worth): round(share * 20) for place in world_of.MOODS for worth, share in shares.items()})
            found = world_of.judge(self.world, self.told())
            self.assertTrue(all(right == total > 0 for right, total in found.values()), (kind, found))
        few, usual = world_of.world(3, kind="few ordinary"), world_of.world(3, kind="few ordinary")
        usual.shares = world_of.SHARES
        name = few.evaluations[0].name
        self.assertLess(world_of.knowing(few)[name]["ordinary"], world_of.knowing(usual)[name]["ordinary"], "the same votes, but ordinary things are rarer")

    def test_a_verdict_that_changes_while_nobody_votes_is_found(self):
        votes = [world_of.Vote(day, voter, "e", 1) for day, voter in enumerate("bcdf", 1)]
        world = world_of.World({name: "fair" for name in "abcdf"}, [world_of.Evaluation("e", "tools.example", "a", 0, "good", "good", 0)], [*votes, world_of.Vote(35, "", "e", -1), world_of.Vote(55, "b", "e", -1)])
        said = lambda *tiers: {day: {"e": {"tier": tier}} for day, tier in zip((30, 40, 50, 60), tiers)}
        failed = []
        self.assertEqual(world_of.steady(world, said("premium", "premium", "neutral", "discount"), failed), (1, 2), "the guest does not count; after the last vote anything may be said")
        self.assertEqual(failed, ["e day 50: premium to neutral"])
        self.assertEqual(world_of.steady(world, {}), (0, 0))

    def test_the_days_are_played_in_order(self):
        seen = []
        world_of.play(self.world, lambda e: seen.append(("write", e.name)), lambda v: seen.append(("vote", v.evaluation)), lambda day: seen.append(("day", day)))
        self.assertEqual([day for what, day in seen if what == "day"], list(range(world_of.DAYS)))
        for e in self.world.evaluations:
            first = next((i for i, item in enumerate(seen) if item == ("vote", e.name)), len(seen))
            self.assertLess(seen.index(("write", e.name)), first)


if __name__ == "__main__":
    unittest.main()
