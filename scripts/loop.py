#!/usr/bin/env python3
"""Drive the loops. Start every session, and every wake-up, with ``next`` and do its first line.

    python scripts/loop.py next                                   # what to do now: harness first, then whose turn it is
    python scripts/loop.py show logis-center.pages                # what this axis is, how an app gets to each stage, what was learned
    python scripts/loop.py missing logis-center.pages             # what the current step still needs
    python scripts/loop.py advance logis-center.pages             # leave the step; refused while something is missing
    python scripts/loop.py fail logis-center.pages --why "..."    # no gain in development: again, then the next layer
    python scripts/loop.py climb logis-center.pages --why "..."   # step plan: this layer has just helped here, and this is as far as it goes (a number)
    python scripts/loop.py fix logis-center.pages --why "..."     # record a repaired defect (step decide, claim fix)
    python scripts/loop.py freeze logis-center.pages              # before the held-out cases are answered (claim gain)
    python scripts/loop.py again logis-center.pages               # before the change: judge the scenario anew
    python scripts/loop.py hand logis-center.fields --to louis-vision.documents --why "what fails" [--about one-world.4]   # down, or up: "use this"
    python scripts/loop.py take louis-vision.documents --check "test name or line of the log"
    python scripts/loop.py job logis-center.pages --job "..." --log L --done-text T --restart "..." [--silent-minutes 30]
    python scripts/loop.py park logis-center.pages --waits-for user --why "..."      python scripts/loop.py unpark logis-center.pages

    python scripts/loop.py show benchmark.one-world               # the level above the projects walks the same steps with the same commands
    python scripts/loop.py hand one-world.4 --why "what kind of failure"      # a leg that broke goes to the axis it belongs to
    python scripts/loop.py ring                                   # who uses whom, what is behind, who has to look again, does the ring rest
    python scripts/loop.py ring --learned "..."                   # close the turn once it rests; its judge is kept for the next one
    python scripts/loop.py journey                                # how far every improvement got: commit, app, main, the projects above, the benchmark again
    python scripts/loop.py join logis-center.pages --commits a1b2c3d,e4f5a6b [--layer rule]      # what was changed without a round goes through one

    python scripts/loop.py test                                   # the harness's own tests; needed after every change of it
    python scripts/loop.py health                                 # how much the harness sees, and its blind spots
    python scripts/loop.py miss --why "what got through" --found-by user
    python scripts/loop.py guard M-07 --check tests/test_loop_state.py::test_name
    python scripts/loop.py review --learned "..."                 # after every project had its turn
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import checkouts, ci, harness, journey, judge, known_bugs, loop_state, project_profile, relay, ring, round_card  # noqa: E402
from benchloop.improvement_loop import fixed, record_loop  # noqa: E402
from benchloop.loop_state import Blocked  # noqa: E402

LOOPS = ROOT / "loops"
ON_AXIS = ("show", "start", "missing", "advance", "again", "fail", "climb", "fix", "freeze", "hand", "take", "job", "join", "park", "unpark")


def say(world: loop_state.World, tracks: dict) -> None:
    rows = loop_state.next_actions(world, tracks, harness.wrong(world, tracks))
    for n, row in enumerate(rows, 1):
        print(f"{n}. [{row['kind']}] {row['axis']} {row.get('round', '')} {row.get('step', '')}: {row['do']}")
    for name, bench in world.benchmarks.items():
        if bench.get("official"):
            print(f"   official {name}: {loop_state.official_state(bench, date.today())}")
    for key, loop_id, files in loop_state.uncommitted(world, tracks):
        print(f"   not committed yet, commit it here (push and merge are the user's): {key} {loop_id}: {', '.join(files)}")


def show(world: loop_state.World, key: str, track: dict | None) -> None:
    project, axis = key.partition(".")[0], world.axes[key]
    profile, seen = relay.PROFILE if relay.is_parent(key) else world.profiles[project], ((track or {}).get("seen") or {"stages": {}, "level": 0})
    print(f"{project}: {profile['is']}\n  not here: " + "; ".join(profile["never"]))
    print(f"{key} = {axis['name']}: {axis['ability']}\n  only here: {axis['only_here']}")
    for stage, way in world.ways(key).items():
        row = next(s for s in axis["flow"] if s["stage"] == stage)
        code = row.get("code") or (f"{row['leg']} of {row['axis']}" if row.get("leg") else ", ".join(way))
        result = seen["stages"].get(stage)
        print(f"  {stage} [{code}]\n     {'%d of %d checks' % tuple(result) if result else 'not measured'}; "
              + ("app: " + " -> ".join(step.split(":", 1)[1] for step in way) if way else "NO APP GETS THERE"))
    print(f"  scenario (level {seen['level']}): {axis['scenario']['family']}\n     {axis['scenario']['command']}\n     harder: " + "; ".join(axis["scenario"]["harder"]))
    for layer in project_profile.layers(axis):
        print(f"  {'>' if track and track['round']['layer'] == layer else ' '} {layer}: {axis['levers'][layer]}")
    print("  stands on: " + (", ".join(axis.get("relies_on") or []) or "nothing") + "; carries: " + (", ".join(world.above(key)) or "nothing"))
    print("  benchmarks: " + (", ".join(axis.get("benchmarks") or []) or "none"))
    for text in axis.get("learned") or []:
        print(f"  learned: {text}")
    print("".join(line + "\n" for line in known_bugs.lines(world, key)), end="")
    for row in ((track or {}).get("history") or [])[-6:]:
        print(f"  history: {row['round']} {row['decision']} {row.get('loop_id') or row.get('why') or ''}")


def record_fix(world: loop_state.World, track: dict, why: str) -> dict:
    if track["step"] != "decide":
        raise Blocked("a fix is recorded at the step decide")
    card, key = world.card(track), track["axis"]
    if card.get("claim") != "fix":
        raise Blocked("the card claims a gain: loop.py freeze, then scripts/run_improvement_loop.py")
    problems = round_card.check(card, "decide", axis=world.axes[key], ways=world.ways(key), repo=world.repo(key), base=ROOT)
    if problems:
        raise Blocked("\n".join(problems))
    stage, flow = card["change"]["stage"], world.axes[key]["flow"]
    before, after = (round_card.measured_stages(card[run], flow, ROOT, run)[0].get(stage) for run in ("nn", "nn_after"))
    row = fixed(project=card["project"], axis=card["axis"], stage=stage, before=before, after=after or (0, 0), tests=card["change"]["tests"])
    row["round"] = {"card": track["round"]["card"], "stage": stage, "files": card["change"]["files"]}
    return record_loop(row, change=why, ledger=world.ledger)


def keep_run(key: str, seen: dict) -> None:
    """Every accepted scenario run stays in the ledger, so that it can be seen whether an axis gets better over time."""
    row = {"family": key, "level": seen["level"], "stages": seen["stages"], "log": seen["log"], "recorded_at": seen["at"],
           "status": "PASS" if all(passed == total for passed, total in seen["stages"].values()) else "FAIL"}
    with (ROOT / "ledger" / "nn_test_runs.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["next", "test", "health", "miss", "guard", "review", "ring", "journey", *ON_AXIS])
    parser.add_argument("name", nargs="?", default="")
    for name in ("--why", "--check", "--to", "--learned", "--log", "--done-text", "--restart", "--about", "--commits", "--layer"):
        parser.add_argument(name, default="")
    parser.add_argument("--found-by", choices=harness.FOUND_BY)
    parser.add_argument("--waits-for", choices=loop_state.WAITS_FOR)
    parser.add_argument("--silent-minutes", type=int, default=30)
    parser.add_argument("--job", dest="job_name", default="the job")
    args = parser.parse_args()
    world, tracks = loop_state.World(ROOT), loop_state.load(LOOPS)
    key = args.name if args.name in world.axes else next((k for k in world.axes if k.partition(".")[2] == args.name), args.name)
    leg = args.name if args.name in relay.every_leg(world.benchmarks) else ""
    if args.what in ON_AXIS and not (leg and args.what == "hand") and (key not in world.axes or key not in tracks and args.what not in ("show", "start")):
        parser.error("choose one of " + ", ".join(world.axes))
    track, now = tracks.get(key), datetime.now(timezone.utc)
    try:
        if args.what == "next":
            say(world, tracks)
        elif args.what == "test":
            row = harness.run_tests(ROOT, now=now)
            print(f"{row['ran']} tests, {row['skipped']} skipped, {len(row['failed'])} failed", *row["failed"], sep="\n  ")
            if row["red_beside_others"]:
                print("red beside the others and green alone, so the machine was too busy for them; look closer if one stays on this list:", *row["red_beside_others"], sep="\n  ")
            return 1 if row["failed"] else 0
        elif args.what == "health":
            print(json.dumps(harness.numbers(world, tracks)))
            print("\n".join([*harness.blind_spots(world, tracks), *ci.lines({name: str(one["repo"]) for name, one in world.profiles.items()})]))
        elif args.what == "review":
            print(json.dumps(harness.review(world, tracks, args.learned, now), ensure_ascii=False))
        elif args.what in ("miss", "guard"):
            known = harness.misses(ROOT)
            if args.what == "miss":
                if not (args.why and args.found_by):
                    raise Blocked("--why and --found-by are needed")
                known.append({"id": f"M-{checkouts.next_number(ROOT / 'harness' / 'misses.json', 'M', len(known)):02d}", "date": date.today().isoformat(), "what": args.why, "found_by": args.found_by, "guard": args.check or None})
            else:
                miss = next((m for m in known if m["id"] == args.name), None)
                if miss is None or not harness.guarded({"guard": args.check}, ROOT):
                    raise Blocked("give the id of the miss and an existing test as tests/file.py::test_name")
                miss["guard"] = args.check
            loop_state.save(ROOT / "harness", "misses", known)
            print(known[-1] if args.what == "miss" else miss)
        elif args.what == "ring":
            if args.learned:
                try:
                    today = judge.program()
                except judge.JudgeMissing:
                    today = None
                print(json.dumps({key: value for key, value in ring.close(world, tracks, args.learned, today, now).items() if key != "seen"}, ensure_ascii=False))
                for name, one in tracks.items():
                    loop_state.save(LOOPS, name, one)
            else:
                print("\n".join(ring.show(world, tracks)))
        elif args.what == "journey":
            print("\n".join(journey.Journeys(world, tracks, now=now).report()))
        elif args.what == "show":
            show(world, key, track)
        elif args.what == "missing":
            print("\n".join(loop_state.missing(track, world)) or "nothing; advance")
        elif args.what == "freeze":
            if track["step"] != "decide":
                raise Blocked("freeze at the step decide")
            print(round_card.freeze(world.card(track)))
        elif args.what == "fix":
            print(json.dumps(record_fix(world, track, args.why), ensure_ascii=False))
        else:
            if args.what == "start":
                if track:
                    raise Blocked(f"{key} has its loop already")
                tracks[key] = track = loop_state.new_track(key, project_profile.layers(world.axes[key])[0])
            elif args.what == "advance":
                ended, looked = len(track["history"]), track["seen"]
                print("now:", loop_state.advance(track, world, now))
                if track["seen"] != looked:
                    keep_run(key, track["seen"])
                if len(track["history"]) > ended:
                    print("look again:", loop_state.spread(tracks, world, key, now) or "nobody")
            elif args.what == "again":
                print("now:", loop_state.look_again(track, world))
            elif args.what == "fail":
                print("now:", loop_state.fail(track, world, args.why, now), track["round"])
            elif args.what == "climb":
                print("the layer is now", loop_state.climb(track, world, args.why))
            elif args.what == "join":
                print("now:", loop_state.join(tracks, world, key, args.commits.replace(",", " ").split(), args.layer))
                print(f"written into {track['round']['card']}. nn is the last run from before the commits. If they were lying in the checkout already then, or something else was changed since, run base_commit instead. Still needed:")
                print("\n".join(loop_state.missing(track, world)) or "nothing; advance")
            elif args.what == "hand" and leg:
                child = relay.hand_down(tracks, world, leg, args.why, now)
                print("handed to", child)
                if parent := tracks.get(f"{relay.PARENT}.{leg.rpartition('.')[0]}"):
                    loop_state.handed(parent, world, leg, child, now)
            elif args.what == "hand":
                loop_state.hand_over(tracks, world, key, args.to, args.why, now, args.about)
            elif args.what == "take":
                item = next((row for row in track["inbox"] if not row.get("check")), None)
                if item is None or not args.check:
                    raise Blocked("nothing was handed over, or --check is missing")
                item["check"] = args.check
            elif args.what == "job":
                if not (args.log and args.done_text and args.restart):
                    raise Blocked("--log, --done-text and --restart are needed, so that the job can be found and started again")
                track["job"] = {"what": args.job_name, "log": args.log, "done_text": args.done_text, "restart": args.restart,
                                "silent_minutes": args.silent_minutes, "started": now.isoformat()}
            elif args.what == "park":
                if not (args.waits_for and args.why):
                    raise Blocked("--waits-for and --why are needed")
                track["parked"] = {"waits_for": args.waits_for, "why": args.why, "since": date.today().isoformat()}
            else:
                track.pop("parked", None)
            for name, one in tracks.items():
                loop_state.save(LOOPS, name, one)
            for name, bench in world.benchmarks.items():
                loop_state.save(ROOT / "benchmarks", name, bench)
    except ValueError as error:
        print(error)
        print("STOP")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
