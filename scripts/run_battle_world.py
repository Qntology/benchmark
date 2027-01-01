#!/usr/bin/env python3
"""louis-vision's player in matches of its own battleground: play them, then count what it sensed and what place it took.

    python scripts/run_offline.py --log RUN.log --repo LOUIS_VISION -- python scripts/run_battle_world.py run PROGRAM GAMES.jsonl --first 910001 --count 16
    python scripts/run_battle_world.py count GAMES.jsonl RUN.log
    … run PROGRAM GAMES.jsonl --bots high              # how the bots play: old, low, middle, high, mixed
    … drill PROGRAM TRIALS.jsonl --first 920001 --count 12; … count-drills TRIALS.jsonl RUN.log
    … run PROGRAM GAMES.jsonl --rules official_like    # plane, official keys, real bullets, four kilometres, cars, two maps; up to 26 minutes
    … curve PROGRAM --first 987001 --count 16          # how many bots are left over time, beside what the board of AUBG lets expect
    … run PROGRAM GAMES.jsonl --setting realtime       # the game does not wait while the player decides; --pace 33,270,9 (always, eyes, ear in ms)
    … run PROGRAM TOLD.jsonl --told people,sounds      # diagnosis: which sense holds how much of the score. Never a score.

PROGRAM is the runtime without a window (``cargo build -p sandbox-runtime --bin lines``). It gets the commands of the app's screen.
The points are those of our own mode. They are not points of AUBG and cannot be set beside them.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import battle_world, round_card, seeds  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

STAGES = {"시작하기": ("begins", "steps of a beginning were made: down from the plane within 150 s, beside a house, a rifle within 90 s of landing"),
          "화면의 글자와 지도": ("signs", "signs of the screen (heading, health, kits, rounds, and place and zone on the open map) were read as they are"),
          "사람과 물건 보기": (("people", "things"), "people within 100 m and things within 25 m were seen in their place, none was invented"),
          "걸어갈 쪽 보기": ("open", "directions were known to be open or closed"),
          "소리 듣기": (("sounds", "shooters"), "foreign shots and steps were heard on their side, everybody who shot where several did, none was invented"),
          "제때 답하기": ("time", "decisions took no more than three steps of the game (100 ms) on this machine"),
          "길 찾아 가기": ("runs", "runs came more than half as far as they were meant to, and what the island lets it do was done at least once"),
          "싸우고 살아남기": ("places", "points for the place were earned with its own senses, and rifles with rounds beside them were loaded{again}")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "count", "scores", "drill", "count-drills", "curve"])
    parser.add_argument("files", type=Path, nargs="+", help="run: PROGRAM GAMES, count: GAMES RUN.log, scores: GAMES… OUT.json (and OUT.groups.json), curve: PROGRAM")
    parser.add_argument("--first", type=int, default=910001)
    parser.add_argument("--count", type=int, default=16)
    parser.add_argument("--bots", choices=["old", *battle_world.LEVELS, "mixed", "calm"], help="left out: old on the island, high with --rules official_like")
    parser.add_argument("--rules", default="island", choices=battle_world.RULES)
    parser.add_argument("--setting", default="standard", choices=battle_world.SETTINGS)
    parser.add_argument("--pace", help="ALWAYS,EYES,EAR in ms, with --setting realtime; without it what the app measured on this machine")
    parser.add_argument("--drills", default=",".join(battle_world.DRILLS))
    parser.add_argument("--told", default="", help="people, things, ways, sounds: senses exchanged for the truth")
    parser.add_argument("--beside", type=Path, help="count: the matches of the other program that these are compared with; what that one does not say is not asked here either")
    parser.add_argument("--beside-log", type=Path, help="count: the RUN.log of the other program; the islands of the two must be the same one")
    parser.add_argument("--judge", default="", help="AXIS-ROUND of a frozen card: these seeds were kept for its decision")
    args = parser.parse_args()
    if args.what in ("run", "drill"):
        print(seeds.ask(ROOT, args.first, args.count, judge=args.judge, frozen=seeds.rounds(round_card._rows(round_card.FREEZES)), told=filter(None, args.told.split(","))), flush=True)
    if args.what == "scores":
        *games, target = args.files
        found, groups = battle_world.scores(json.loads(line) for file in games for line in file.read_text(encoding="utf-8").splitlines() if line.strip())
        target.write_text(json.dumps(found, indent=1), encoding="utf-8")
        target.with_suffix(".groups.json").write_text(json.dumps(groups, indent=1), encoding="utf-8")
        print(f"{len(found)} matches of {len(set(groups.values()))} seeds, {battle_world.HIGHEST * sum(found.values()) / max(len(found), 1):.2f} points a match")
        return 0
    if args.what == "run":
        pace = dict(zip(("always", "eyes", "ear"), map(int, args.pace.split(",")), strict=True)) if args.pace else None
        if words := [word for word in os.environ.get("BATTLE_TRY", "").replace(",", " ").split() if word in battle_world.ISLAND_WORDS]:
            print("ISLAND WITH " + " ".join(words), flush=True)  # for the bots too
        app = battle_world.App(args.files[0], os.environ)
        with args.files[1].open("w", encoding="utf-8") as out:
            for game in battle_world.play(app, battle_world.matches(args.first, args.count), filter(None, args.told.split(",")), args.bots or ("old" if args.rules == "island" else ""), args.setting, pace, args.rules):
                out.write(json.dumps(game, ensure_ascii=False) + "\n")
                out.flush()
                if not game["reply"].get("ok"):  # an app that cannot play says so itself
                    print("battle_play", json.dumps(game["reply"], ensure_ascii=False)[:300], flush=True)
        app.close()
        print("BATTLE_WORLD_END")
        return 0
    if args.what == "curve":
        app = battle_world.App(args.files[0], os.environ)
        for second, left in battle_world.curve(app, args.first, args.count, args.rules).items():
            wanted = battle_world.LEFT.get(second)
            print(f"LEFT after {second} s: {left:.0f}" + (f", in AUBG about {wanted}" + ("" if abs(left - wanted) <= 10 else ": NOT LIKE IT, so places of this island say little") if wanted else ""))
        app.close()
        return 0
    if args.what == "drill":
        app = battle_world.App(args.files[0], os.environ)
        with args.files[1].open("w", encoding="utf-8") as out:
            for trial in battle_world.drill(app, args.first, args.count, filter(None, args.told.split(",")), args.drills.split(",")):
                out.write(json.dumps(trial, ensure_ascii=False) + "\n")
                out.flush()
        app.close()
        print("BATTLE_DRILLS_END")
        return 0
    if args.what == "count-drills":
        trials = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
        failed: list[str] = []
        found = battle_world.judge_drills(trials, failed)
        if any((trial["reply"].get("result") or {}).get("told") for trial in trials):
            print("TOLD: a diagnosis, not a score. Passed when told: " + ", ".join(
                f"{name} {level} {sum((t['reply'].get('result') or {}).get('end', {}).get('passed', False) for t in trials if t['trial']['drill'] == name and t['trial']['level'] == level and not t.get('again'))}"
                f"/{sum(t['trial']['drill'] == name and t['trial']['level'] == level and not t.get('again') for t in trials)}" for name in battle_world.DRILLS for level in battle_world.LEVELS))
        # A line of its own for every drill and level: put together with the thousands of checks of a stage, a drill that is lost would not be seen.
        for name in battle_world.DRILLS:
            for level in battle_world.LEVELS:
                if (name, level) in found:
                    print(f"DRILL {name} {level}: {found[name, level][0]} of {found[name, level][1]} passed with its own senses")
        print(f"The first trial went the same way again: {found.get(('again', ''), (0, 0))[0] == 1}")
        return 0
    games = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    log = args.files[1].read_text(encoding="utf-8", errors="replace")
    if faults := battle_world.broken(log):
        print(f"STOP: a sense of the player failed {len(faults)} times, so this run says nothing about it: {faults[0][:200]}")
        return 1
    if wrong := battle_world.misfits(log):
        print(f"STOP: guns carried parts that do not go on them, so this is not the field we mean: {'; '.join(wrong[:5])}")
        return 1
    if args.beside_log and (words := battle_world.another_island(log, args.beside_log.read_text(encoding="utf-8", errors="replace"))):
        print(f"STOP: these two runs were played on different islands ({', '.join(words)} changes it for the bots too), so they say nothing about the player")
        return 1
    if args.beside:
        games, dumb = battle_world.alike(games, [json.loads(line) for line in args.beside.read_text(encoding="utf-8").splitlines()])
        if dumb:
            print(f"NOT ASKED, for the program beside this one does not say it: {', '.join(dumb)}")
    own = [game for game in games if not game.get("again")]
    results = [game["reply"].get("result") or {} for game in own]
    ends = [result["result"] for result in results if result]
    if any(result.get("told") for result in results):
        print("TOLD: a diagnosis, not a score")
    if ends:
        print(f"OUR OWN ISLAND, official: false; {len(own)} matches, {len(ends)} played, rules {sorted({result.get('rules', 'island') for result in results if result})}, setting {sorted({result.get('setting', 'standard') for result in results if result})}, bots {sorted({str(result.get('bots')) for result in results if result})}, senses {sorted({result['senses'] for result in results if result})}, {sum(game['seconds'] for game in games):.0f} s; points {battle_world.mean_points(games):.2f}, "
              f"place {statistics.median(end['place'] for end in ends):.0f}, kills {statistics.mean(end['kills'] for end in ends):.2f}, armed {sum(end['armed'] for end in ends)}, dead by the zone {sum(end['died_of'] == 'zone' for end in ends)}")
    if shots := sum(end["shots"] for end in ends if "shots_at_dead" in end):
        print(f"SHOTS: {shots}, of them {sum(end.get('shots_at_dead', 0) for end in ends)} at somebody who was dead already, {sum(end['hits'] for end in ends)} hit")
    if any(end.get("empty_s") is not None for end in ends):
        print(f"EMPTY RIFLE with rounds beside it: {sum(end.get('empty_s') or 0 for end in ends):.0f} of {sum(end['survival_s'] for end in ends):.0f} s alive, longest {max(end.get('empty_s') or 0 for end in ends):.0f} s")
    failed: list[str] = []
    found, played = battle_world.judge(games, log, failed), battle_world.games(log)[:len(own)]
    if compass := [game["heading"] for game in played if "heading" in game]:
        print(f"COMPASS: known right {sum(right for right, _ in compass)} of {sum(asked for _, asked in compass)} times")
    if compass := [game["compass"] for game in played if "compass" in game]:
        print(f"COMPASS: read right {sum(right for right, _ in compass)} of {sum(asked for _, asked in compass)} times, before the player set it right by what it had turned")
    away, asked, middle = battle_world.lost(log)
    if asked:
        print(f"PLACE: off by {middle:.1f} m in the middle, and more than {battle_world.LOST_M:.0f} m {away} of {asked} times" + ("; IT DOES NOT KNOW WHERE IT IS: look at its reading of the map before anything else" if away * 20 > asked else ""))
    if did := battle_world.used(own):
        never = [what for what, much in did.items() if not much]
        print("USED: " + ", ".join(f"{what} {much:.0f}" for what, much in did.items()) + (f"; NEVER USED though the island has it: {', '.join(never)}" if never and len(own) >= battle_world.USED_IN else ""))
    for stage, (parts, means) in STAGES.items():
        parts = (parts,) if isinstance(parts, str) else parts
        right, total = (sum(found[part][side] for part in parts) for side in (0, 1))
        if "begins" in parts and not total:
            continue  # these matches begin on the ground
        print(f"STAGE {stage}: {right} of {total} {means.format(again=', and the first match goes the same way again' if len(own) < len(games) else '')}")
        if "begins" in parts:
            names = [f"{(game.get('world') or {}).get('seed')}: {name}" for game in own for name in battle_world.begins(game)[2]]
            # Behind its stage, before the names: there it is looked for.
            print(f"EACH {stage}: " + " ".join(f"{right}/{asked}" for right, asked, _ in map(battle_world.begins, own)))
            print(fails(stage, names))
        elif "places" in parts:
            # The points alone: an app that does not say how long its rifle was empty has a check less, and its shares could not be set beside those of one that does.
            each = [((battle_world.points(game) or (0, 0))[0], battle_world.MOST) for game in own]
            again = [f"{right - sum(one for one, _ in each)}/1"] if total > sum(most for _, most in each) else []
            print(f"EACH {stage}: " + " ".join([*(f"{one}/{most}" for one, most in each), *again]))
            print(fails(stage, failed))
        else:  # where it goes decides what it meets, so every match is compared with itself
            print(f"EACH {stage}: " + " ".join(f"{sum(game[part][0] for part in parts)}/{sum(game[part][1] for part in parts)}" for game in played))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
