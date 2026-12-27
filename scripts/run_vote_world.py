#!/usr/bin/env python3
"""Three months of votes on premium-discount's own server: what the app then says about every evaluation.

    python scripts/run_offline.py --log RUN.log --set PD_MODEL_DIR=… --set PD_DATA_DIR=<empty> -- python scripts/run_vote_world.py run PROGRAM VERDICTS.jsonl --seeds 1 2 3 [--kinds usual "mostly good" …] --checkout PREMIUM_DISCOUNT --built PREMIUM_DISCOUNT --modules NODE_MODULES
    python scripts/run_vote_world.py count VERDICTS.jsonl
    python scripts/run_vote_world.py score VERDICTS.jsonl SCORES.json --groups GROUPS.json     # for a decision: one number for every evaluation, and its world

Everybody writes and votes at the server as the app would send it; one of them uses the app itself, signs in by mail
and votes there. The verdicts are read with the app.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import random
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import pd_server, vote_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402
from benchloop.meaning_world import App  # noqa: E402

START = 1_788_000_000_000  # a moment in 2026; the clock of the server is the scenario's
MEANS = {"근거의 무게": (("votes", "better"), "tallies hold the last vote of everybody with a name who has not written it, and of two evaluations of a place the clearly better one got the higher value"),
         "평결": (("tier", "opposite", "steady"), "evaluations whose votes speak clearly got the verdict that a judge gives who knows every person and place, none got the opposite, and no verdict changed while nobody voted there")}


def key(*of: Any) -> str:
    return hashlib.sha256(repr(of).encode()).hexdigest()


def post(server: pd_server.Server, person: int, path: str, body: dict[str, Any], session: tuple[str, str] | None) -> dict[str, Any]:
    headers = {"content-type": "application/json", **({"x-oauth-hash": session[0], "x-oauth-token": session[1]} if session else {})}
    for _ in range(3):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(server.url(person) + path, data=json.dumps(body).encode(), headers=headers), timeout=30) as reply:
                return json.loads(reply.read())
        except urllib.error.HTTPError as error:
            said = error.read().decode()
            if error.code != 429:
                raise RuntimeError(f"{path}: {error.code} {said[:300]}") from None
            server.do("now", at=server.do("cron")["now"] + 61_000)  # too much for a minute
    raise RuntimeError(f"{path}: {said[:300]}")


def one_world(seed: int, kind: str, program: Path, args: argparse.Namespace, folder: Path) -> dict[str, Any]:
    world = vote_world.world(seed, kind=kind)
    people = {name: (number, (key(seed, name, "hash")[:40], key(seed, name, "token"))) for number, name in enumerate(world.people, 1)}
    with pd_server.Server(args.checkout, args.built, args.modules, folder / "server") as server:
        server.do("now", at=START)
        for name, (_, (session, token)) in people.items():
            server.signed_in(session, token=token, email=f"{name}@example.org")
        me = next(name for name, habit in world.people.items() if habit == "fair")
        (folder / "app").mkdir()
        app = App(program, {**os.environ, "PD_DATA_DIR": str(folder / "app"), "PD_SERVER_URL": server.url(people[me][0])})

        def say(command: str, **given: Any) -> dict[str, Any]:
            reply = app.call(command, **given)
            if command not in said:
                said.add(command)
                print(command, json.dumps(reply, ensure_ascii=False)[:300], flush=True)
            if not reply.get("ok"):
                raise RuntimeError(f"{command}: {reply}")
            return reply["result"]

        said: set[str] = set()
        say("cmd_app_status")
        server.signed_in(say("cmd_login_start")["address"].split(".")[0], email=f"{me}@example.org")
        say("cmd_login_status")
        ids: dict[str, str] = {}

        def write(evaluation: vote_world.Evaluation) -> None:
            number, session = people[evaluation.writer]
            rng, text = random.Random(key(seed, evaluation.name)), f"{evaluation.name}: what I think of it"
            vector = [rng.gauss(0, 1) for _ in range(768)]
            length = math.sqrt(sum(x * x for x in vector))
            sent = post(server, number, "/evaluations", {"request_id": str(uuid.UUID(key(seed, evaluation.name)[:32])), "cc": evaluation.place, "text": text, "text_hash": hashlib.sha256(text.encode()).hexdigest(), "vector": [x / length for x in vector]}, session)
            ids[evaluation.name] = sent["id"]

        def vote(vote: vote_world.Vote) -> None:
            if vote.voter == me:
                if say("cmd_vote", id=ids[vote.evaluation], value=vote.value).get("status") == "queued":
                    print("a vote of the app waits", flush=True)
                return
            number, session = people.get(vote.voter, (len(people) + 1, None))
            post(server, number, "/evaluations/votes", {"request_id": key(seed, "vote", next(count)), "id": ids[vote.evaluation], "value": vote.value, "kind": "vote"}, session)

        count = iter(range(10 ** 9))
        last = START + vote_world.DAYS * vote_world.DAY
        readings: dict[int, dict[str, Any]] = {}

        def read() -> dict[str, Any]:
            names, found = {id_: name for name, id_ in ids.items()}, {}
            for i in range(0, len(ids), 50):
                for verdict in say("cmd_verdicts", ids=list(ids.values())[i:i + 50], refresh=True)["verdicts"]:  # the app keeps a verdict for ten minutes of its own clock, in which ten days pass here
                    found[names[verdict["id"]]] = {part: verdict[part] for part in ("up", "down", "value", "evidence", "tier", "rank", "reasons")}
            return found

        def pass_day(day: int) -> None:
            server.leap(START + (day + 1) * vote_world.DAY, turns=len(ids) // 25 + 1 if day == vote_world.DAYS - 1 else 0)
            if day in vote_world.READ_ON:
                readings[day] = read()

        vote_world.play(world, write, vote, pass_day)
        app.close()
        found = readings[vote_world.DAYS - 1]
        return {"seed": seed, "kind": kind, "days": (server.now - last) // vote_world.DAY + vote_world.DAYS, "verdicts": found,
                "readings": {day: {name: {"tier": said["tier"]} for name, said in verdicts.items()} for day, verdicts in readings.items()}}


def played_world(played: dict[str, Any]) -> vote_world.World:
    return vote_world.world(played["seed"], kind=played.get("kind", "usual"))


def named(played: dict[str, Any]) -> str:
    """Runs from before there were kinds keep the names of their checks."""
    kind = played.get("kind", "usual")
    return str(played["seed"]) if kind == "usual" else f"{played['seed']} {kind}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "count", "score"])
    parser.add_argument("files", type=Path, nargs="+", help="run: PROGRAM VERDICTS, count: VERDICTS, score: VERDICTS SCORES")
    parser.add_argument("--seeds", type=int, nargs="+", default=[20260501])
    parser.add_argument("--kinds", nargs="+", choices=list(vote_world.KINDS), default=["usual"], help="run: every seed is played in each of these kinds of worlds")
    parser.add_argument("--groups", type=Path)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--built", type=Path)
    parser.add_argument("--modules", type=Path)
    args = parser.parse_args()
    if args.what == "run":
        with args.files[1].open("w", encoding="utf-8") as out:
            for seed, kind in itertools.product(args.seeds, args.kinds):
                with tempfile.TemporaryDirectory(dir=os.environ["PD_DATA_DIR"], ignore_cleanup_errors=True) as folder:
                    out.write(json.dumps(one_world(seed, kind, args.files[0], args, Path(folder)), ensure_ascii=False) + "\n")
                    out.flush()
        print("VOTE_WORLD_END")
        return 0
    worlds = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    if args.what == "score":
        found = {f"{named(played)}/{name}": value for played in worlds for name, value in vote_world.scores(played_world(played), played["verdicts"]).items()}
        args.files[1].write_text(json.dumps(found), encoding="utf-8")
        if args.groups:  # the votes of one world come from the same people
            args.groups.write_text(json.dumps({case: case.split("/")[0] for case in found}), encoding="utf-8")
        print(f"{sum(found.values()) / len(found):.4f} over {len(found)} evaluations of {len(worlds)} worlds")
        return 0
    total: dict[str, list[int]] = {part: [0, 0] for parts, _ in MEANS.values() for part in parts}
    by_kind: dict[str, dict[str, list[int]]] = {}
    failed: dict[str, list[str]] = {}
    for played in worlds:
        wrong: dict[str, list[str]] = {}
        world = played_world(played)
        counts = {**vote_world.judge(world, played["verdicts"], wrong), "steady": vote_world.steady(world, {int(day): said for day, said in (played.get("readings") or {}).items()}, wrong.setdefault("steady", []))}
        own = by_kind.setdefault(played.get("kind", "usual"), {part: [0, 0] for part in total})
        for part, count in counts.items():
            for i in (0, 1):
                total[part][i] += count[i]
                own[part][i] += count[i]
            failed.setdefault(part, []).extend(f"{part} {named(played)} {name}" for name in wrong.get(part, []))
    print(f"{len(worlds)} worlds of three months, {sum(len(played_world(w).votes) for w in worlds)} votes for {sum(len(w['verdicts']) for w in worlds)} evaluations")
    for stage, (parts, means) in MEANS.items():
        right, of = (sum(total[part][i] for part in parts) for i in (0, 1))
        print(f"STAGE {stage}: {right} of {of} {means} ({', '.join('{} {}/{}'.format(part, *total[part]) for part in parts)})")
        print(fails(stage, [name for part in parts for name in failed[part]]))
    for kind, own in by_kind.items() if len(by_kind) > 1 else ():
        print(f"  {kind}: " + ", ".join(f"{part} {right}/{of}" for part, (right, of) in own.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
