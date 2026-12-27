"""The loops that make every project better at what only it does, and the harness better at seeing it.

Four loops, one inside the other:

    harness      misses get a test, blind stages become visible, after every cycle something here is better
      ring       failures go down level by level and repairs come up, until nobody has to look again (ring.py)
        turn     premium-discount, louis-vision, logis-center and the benchmarks above them take turns, so none is forgotten
          axis   one ability of the project goes through STEPS, always starting from its N:N scenario

    scenario -> sharpen -> scenario ...      until a stage fails, or two sharper versions found nothing
    scenario -> plan -> change -> compare -> decide -> close -> the next project
                         ^          |
                         +- again --+  at most TRIES times, then the next layer: rule, sds, distill, local-model

The state of an axis is one file in ``loops/``, so a loop goes on where it was after a restart, a full context
window or a crash. ``next_actions`` always has an answer.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import date, datetime, timedelta, timezone
from functools import cached_property
from pathlib import Path
from typing import Any

from . import project_profile, relay, ring, round_card
from .improvement_loop import read_loops
from .manifest import REPO_ROOT
from .product_code import Products

STEPS = ("scenario", "sharpen", "plan", "change", "compare", "decide", "close")
TRIES = 2
CHECKED_WITHIN = timedelta(days=7)
WAITS_FOR = ("user", "resource", "new-approach")
UNREACHED = "no app gets there"

DO = {
    "scenario": "run the N:N scenario of the axis with the project's local models and enter the log and the result of every stage in the card",
    "sharpen": "the scenario does not show where to work: make a blind stage visible or the world harder, then run it again",
    "plan": "read the code of the first broken stage and write into the card what will be changed, in which files, with which layer",
    "change": "change the files in the worktree, add a test, connect it to the app, build",
    "compare": "run the scenario again; for a gain also compare on development cases, explore and confirm apart",
    "decide": "fix: loop.py fix. gain: loop.py freeze, answer the held-out cases, scripts/run_improvement_loop.py --round, once",
    "close": "write what was learned into the axis of the profile; take back what was rejected",
}


class Blocked(ValueError):
    """The step cannot be left yet; the message lists what is missing."""


class World:
    """What the steps are checked against: profiles, benchmarks, ledger and the code of the products."""

    def __init__(self, base: Path = REPO_ROOT, ledger: Path | None = None):
        self.base = base
        self.ledger = ledger or base / "ledger" / "improvement_loops.jsonl"
        self.profiles = project_profile.load(base / "projects")
        self.children = project_profile.axes(self.profiles)
        self.benchmarks = load(base / "benchmarks")
        # The benchmarks stand one level above the projects and walk the same steps.
        self.axes = {**self.children, **relay.axes(self.benchmarks, self.children)}

    @cached_property
    def products(self) -> Products:
        return Products(self.profiles)

    def ways(self, key: str, commit: str | None = None) -> dict[str, list[str]]:
        """For every stage of the axis: how an app gets there, now or with the project as it was in a commit."""
        if relay.is_parent(key):
            return relay.ways_in(self, key)
        project = key.partition(".")[0]
        products = Products(self.profiles, {project: commit}) if commit else self.products
        return {stage["stage"]: [] if stage.get("no_app") else products.way_in(project, stage["code"]) for stage in self.axes[key]["flow"]}

    def repo(self, key: str) -> Path:
        return self.base if relay.is_parent(key) else Path(self.profiles[key.partition(".")[0]]["repo"])

    def above(self, key: str) -> list[str]:
        """The axes that stand on this one, relays included."""
        return [other for other, axis in self.axes.items() if key in (axis.get("relies_on") or [])]

    def card(self, track: Mapping[str, Any]) -> dict[str, Any]:
        file = self.base / track["round"]["card"]
        if not file.is_file():
            raise Blocked(f"write the card {track['round']['card']}")
        return json.loads(file.read_text(encoding="utf-8"))

    def decision(self, track: Mapping[str, Any]) -> dict[str, Any] | None:
        return next((row for row in read_loops(self.ledger) if (row.get("round") or {}).get("card") == track["round"]["card"]), None)


def load(folder: Path) -> dict[str, dict[str, Any]]:
    return {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in sorted(folder.glob("*.json"))}


def save(folder: Path, name: str, data: Mapping[str, Any]) -> None:
    # Written beside and moved over: a crash leaves the old state, never half a file.
    folder.mkdir(parents=True, exist_ok=True)
    new = folder / f"{name}.json.new"
    new.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    new.replace(folder / f"{name}.json")


def new_track(key: str, layer: str, number: int = 1) -> dict[str, Any]:
    track: dict[str, Any] = {"axis": key, "step": "scenario", "turn": None, "seen": None, "history": [], "recheck": [], "inbox": [], "uncommitted": []}
    _new_round(track, layer, number)
    return track


def _new_round(track: dict[str, Any], layer: str, number: int) -> None:
    track["round"] = {"id": f"R{number:03d}", "card": f"rounds/{track['axis']}-R{number:03d}.json", "layer": layer, "tries": 0, "sharpened": 0}
    track["step"] = "scenario"


def job_state(job: Mapping[str, Any] | None, now: datetime) -> str:
    """none, running, done or silent. A job that writes nothing for too long is not waited for."""
    if not job:
        return "none"
    log = Path(job["log"])
    if log.is_file():
        if job["done_text"] in log.read_text(encoding="utf-8", errors="replace"):
            return "done"
        last = datetime.fromtimestamp(log.stat().st_mtime, timezone.utc)
    else:
        last = datetime.fromisoformat(job["started"])
    return "silent" if now - last > timedelta(minutes=job["silent_minutes"]) else "running"


def missing(track: Mapping[str, Any], world: World) -> list[str]:
    """What still has to be shown before the current step may be left."""
    step, turn, key = track["step"], track["round"], track["axis"]
    axis = world.axes[key]
    card = world.card(track)
    out = [f"the card says {name} {card.get(name)}, the loop {mine}"
           for name, mine in (("round", turn["id"]), ("project", key.partition(".")[0]), ("axis", key.partition(".")[2])) if card.get(name) != mine]
    if step in ("scenario", "sharpen"):
        results, problems = round_card.measured_stages(card.get("nn"), axis["flow"], world.base, "nn")
        out += problems
        log = world.base / str((card.get("nn") or {}).get("log") or "?")
        if relay.is_parent(key):  # a score of the three together means nothing without knowing which three
            out += relay.who_answered(world, key, log)[1]
        if log.is_file():
            text, at = log.read_text(encoding="utf-8", errors="replace"), datetime.fromtimestamp(log.stat().st_mtime, timezone.utc)
            out += [f"nn.log is older than the change below this axis ({row['because']}); run the scenario again"
                    for row in track["recheck"] if at < datetime.fromisoformat(row["since"])]
            out += [f"handed over by {row['from']}: {row['what']}. Add a check for it to the scenario and name it with loop.py take"
                    if not row.get("check") else f"the log has no {row['check']}" for row in track["inbox"] if not row.get("check") or row["check"] not in text]
        return out + (_check_sharper(card, results, track, world) if step == "sharpen" else [])
    if step == "plan":  # a change below that came after the run: what breaks first may be something else now
        log = world.base / str((card.get("nn") or {}).get("log") or "?")
        at = datetime.fromtimestamp(log.stat().st_mtime, timezone.utc) if log.is_file() else None
        out += [f"nn.log is older than the change below this axis ({row['because']}); loop.py again {key}, then run the scenario again"
                for row in track["recheck"] if at and at < datetime.fromisoformat(row["since"])]
    if step in ("plan", "change", "compare"):
        if step == "plan" and relay.is_parent(key) and not card.get("change") and (leg := relay.leg_of(world, key, (track.get("broken") or [""])[0])):
            return [*out, f"{leg} breaks first, and a leg is repaired by the axis it belongs to: loop.py hand {leg} --why \"what kind of failure\"" ]
        layer, (due, _) = (card.get("change") or {}).get("layer"), _layer_due(track, project_profile.layers(axis), card)
        if layer and layer != due:
            out.append(f"the card changes the layer {layer}, but {due} is next")
        out += round_card.check(card, step, axis=axis, ways=world.ways(key), repo=world.repo(key), base=world.base)
        probes = [bench.get("probe", name) for name, bench in world.benchmarks.items() if bench.get("axis") == key] + [f"nn:{key}"]
        if card.get("claim") == "gain" and card.get("benchmark") and card["benchmark"] not in probes:  # a frozen card cannot be corrected any more
            out.append(f"benchmark {card['benchmark']} is unknown; this axis is decided on {' or '.join(probes)}")
        if step == "compare" and not out and card["claim"] == "fix":
            stage, change = card["change"]["stage"], card["change"]
            before, after = (round_card.measured_stages(card[run], axis["flow"], world.base, run)[0].get(stage) for run in ("nn", "nn_after"))
            # A stage no app got to could not be measured; that an app gets there now and says so is the repair.
            connected = after and (track["broken"] == [stage, UNREACHED] or not before and not world.ways(key, change["base_commit"])[stage])
            (right, total), (was, of) = after or (0, 0), before or (0, 0)
            if total - right >= of - was and not connected:
                out.append(f"nothing was fixed: {stage} still fails {total - right} checks")
        return out
    row = world.decision(track)
    if row is None:
        return [*out, "the ledger has no decision for this card"]
    if step == "decide":
        return out
    if not any(row["loop_id"] in text for text in axis.get("learned") or []):
        where = f"benchmarks/{key.partition('.')[2]}.json" if relay.is_parent(key) else f"projects/{key.partition('.')[0]}.json"
        out.append(f"{where}: write what {row['loop_id']} taught into learned of {key.partition('.')[2]}")
    if row["decision"] == "reject":
        differing = round_card._changed_files(world.repo(key), card["change"]["base_commit"])
        left = [file for file in card["change"]["files"] if differing is None or file in differing]
        out += ["rejected, but still changed: " + ", ".join(left)] if left else []
    return out


def _check_sharper(card: Mapping[str, Any], results: Mapping[str, tuple[int, int]], track: Mapping[str, Any], world: World) -> list[str]:
    """The harness got better: it sees a stage it did not see, or checks more, and has forgotten nothing."""
    sharper, before = card.get("sharpened") or {}, track["seen"]
    out = [f"sharpened.{key} is missing" for key in ("why", "files") if not sharper.get(key)]
    out += [f"sharpened.files: {file} does not exist" for file in sharper.get("files") or [] if not (world.repo(track["axis"]) / file).exists() and not (world.base / file).exists()]
    if (card.get("nn") or {}).get("log") == before["log"]:
        out.append("nn.log is still the run from before; run the sharper scenario")
    fewer = [stage for stage, (_, total) in before["stages"].items() if results.get(stage, (0, 0))[1] < total]
    out += [f"{stage} has fewer checks than before" for stage in fewer]
    if not fewer and sum(total for _, total in results.values()) <= sum(total for _, total in before["stages"].values()):
        out.append("no stage became visible and no check was added")
    return out


def advance(track: dict[str, Any], world: World, now: datetime | None = None) -> str:
    """Leave the current step if its result is there; raises Blocked otherwise. Returns the new step."""
    now = now or datetime.now(timezone.utc)
    if track.get("parked"):
        raise Blocked(f"parked: {track['parked']['why']}")
    problems = missing(track, world)
    if problems:
        raise Blocked("\n".join(problems))
    track.pop("job", None)
    step, key, card = track["step"], track["axis"], world.card(track)
    if step in ("scenario", "sharpen"):
        _look(track, world, card, now)
    elif step == "plan":
        broken = round_card.first_broken(world.axes[key]["flow"], round_card.measured_stages(card["nn"], world.axes[key]["flow"], world.base, "nn")[0], world.ways(key))
        track["broken"] = list(broken or ())
        layer, tries = _layer_due(track, project_profile.layers(world.axes[key]), card)
        track["round"].update(layer=layer, tries=tries)
        track["step"] = "change"
    elif step == "close":
        _close(track, world, card, now)
    else:
        track["step"] = STEPS[STEPS.index(step) + 1]
    return track["step"]


def _look(track: dict[str, Any], world: World, card: Mapping[str, Any], now: datetime) -> None:
    """What the scenario says decides where to work: at a broken stage, or at the scenario itself."""
    axis, turn = world.axes[track["axis"]], track["round"]
    results, _ = round_card.measured_stages(card["nn"], axis["flow"], world.base, "nn")
    level = (track["seen"] or {}).get("level", 0) + (1 if track["step"] == "sharpen" or not track["seen"] else 0)
    track["seen"] = {"level": level, "stages": {stage: list(result) for stage, result in results.items()}, "log": card["nn"]["log"], "at": now.isoformat()}
    if relay.is_parent(track["axis"]):
        track["seen"]["versions"] = relay.who_answered(world, track["axis"], world.base / card["nn"]["log"])[0]
    turn["for"] = [*(turn.get("for") or []), *({"from": item["from"], "trail": item.get("trail") or [item["from"]]} for item in track["inbox"])]
    track["recheck"], track["inbox"] = [], []
    if track["step"] == "sharpen":
        turn["sharpened"] += 1
    broken = round_card.first_broken(axis["flow"], results, world.ways(track["axis"]))
    names = [stage["stage"] for stage in axis["flow"]]
    before = names[:names.index(broken[0])] if broken else names
    blind = [stage for stage in before if stage not in results]
    if turn["sharpened"] < TRIES and (blind or not broken):
        track["step"] = "sharpen"
        track["broken"] = [blind[0], "nobody can see whether it works"] if blind else ["", "everything passes"]
    elif broken:
        track["step"], track["broken"] = "plan", list(broken)
        tried = _tried(track, project_profile.layers(axis))
        # What broke first all the while, and was explained and left for later, is no other failure. Which stage is worked at the card says (_layer_due)
        if tried and broken[0] not in {stage for row in tried for stage in (row.get("stage"), row.get("broken"))}:
            turn.update(layer=project_profile.layers(axis)[0], tries=0)
    else:
        _end(track, {"decision": "held", "why": f"level {level} passes"}, turn["layer"], now)


def _tried(track: Mapping[str, Any], layers: Sequence[str]) -> list[Mapping[str, Any]]:
    """What was tried in vain since the last repair; nothing if an old row does not say at which stage."""
    out = []
    for row in reversed(track["history"]):
        if row.get("decision") in ("adopt", "fix"):
            break
        if row.get("layer") in layers and row.get("decision") in ("dropped in development", "the layer is at its end", "reject"):
            out.append(row)
    return out if all(row.get("stage") for row in out) else []


def _layer_due(track: Mapping[str, Any], layers: Sequence[str], card: Mapping[str, Any]) -> tuple[str, int]:
    """The layer that is next, and how often it was tried in vain. A layer is used up for a failure, not for the axis: the history says of every stage what
    was tried there. That is the stage the card works at; what breaks first may be left for later."""
    turn, stage, tried = track["round"], (card.get("change") or {}).get("stage"), _tried(track, layers)
    for layer in layers if track["step"] == "plan" and stage and tried else ():
        here = [row["decision"] for row in tried if (row["stage"], row["layer"]) == (stage, layer)]
        if len(here) < TRIES and not {"the layer is at its end", "reject"} & {*here}:
            return layer, len(here)
    return turn["layer"], turn["tries"]


def _left_for_later(track: Mapping[str, Any], stage: str | None) -> dict[str, str]:
    """The stage that breaks first, when the card works at another one and says why."""
    broken = (track.get("broken") or [None])[0]
    return {"broken": broken} if broken and broken != stage else {}


def _end(track: dict[str, Any], row: Mapping[str, Any], layer: str, now: datetime) -> None:
    """The round is over and it is the next project's turn. Who asked for a repair is not forgotten as long as there is none. An axis that passes
    everything has none to make any more: somebody else has repaired it, and whoever asked need not wait for this one."""
    track["history"].append({"round": track["round"]["id"], **row})
    track["turn"] = now.isoformat()
    track.pop("broken", None)
    asked = track["round"].get("for") if row.get("decision") not in ("adopt", "fix", "held") else None
    _new_round(track, layer, int(track["round"]["id"][1:]) + 1)
    if asked:
        track["round"]["for"] = asked


def _next_layer(track: dict[str, Any], world: World, row: Mapping[str, Any], now: datetime) -> None:
    """The layer did not help: the next one, and after the last one the axis waits for another idea."""
    layers = project_profile.layers(world.axes[track["axis"]])
    at = layers.index(track["round"]["layer"])
    if at + 1 == len(layers):
        track["parked"] = {"waits_for": "new-approach", "why": "every layer was tried", "since": now.date().isoformat()}
    _end(track, row, layers[(at + 1) % len(layers)], now)


def climb(track: dict[str, Any], world: World, why: str) -> str:
    """The layer has just helped at this stage, and it is measured how far it goes: take the next layer without failing twice first.

    A card may work at a later stage and say why. Then it is enough that the layer has just helped this axis: what it can do
    is in the app, and the number says what it leaves."""
    turn, layers = track["round"], project_profile.layers(world.axes[track["axis"]])
    helped = next((row for row in reversed(track["history"]) if row.get("decision") in ("adopt", "fix")), {})
    if track["step"] != "plan":
        raise Blocked("a layer is left at the step plan, when the scenario shows what is still broken")
    change = (world.card(track).get("change") or {}) if (world.base / turn["card"]).is_file() else {}
    later = change.get("stage") if str(change.get("why_not_first_broken") or "").strip() else None
    stage = later or track["broken"][0]
    if helped.get("layer") != turn["layer"] or not (later or helped.get("stage") == stage):
        raise Blocked(f"the last round did not help {stage} with the layer {turn['layer']}; try that layer first")
    if not re.search(r"\d", why):
        raise Blocked("say with a number how far this layer goes")
    if turn["layer"] == layers[-1]:
        raise Blocked(f"{turn['layer']} is the last layer")
    track["history"].append({"round": turn["id"], "decision": "the layer is at its end", "layer": turn["layer"], "stage": stage, **_left_for_later(track, stage), "why": why})
    turn.update(layer=layers[layers.index(turn["layer"]) + 1], tries=0)
    return turn["layer"]


def _close(track: dict[str, Any], world: World, card: Mapping[str, Any], now: datetime) -> None:
    decided, layers = world.decision(track), project_profile.layers(world.axes[track["axis"]])
    row = {"decision": decided["decision"], "loop_id": decided["loop_id"], "layer": track["round"]["layer"], "stage": card["change"]["stage"], **_left_for_later(track, card["change"]["stage"]),
           "new_answers": not str((card.get("dev") or {}).get("unaffected") or "").strip()}
    if asked := sorted({name for item in track["round"].get("for") or [] for name in item["trail"]}):
        row["asked_by"] = asked  # where the failure came from, up to the leg of the relay that showed it first
    if decided["decision"] in ("adopt", "fix"):
        differing = round_card._changed_files(world.repo(track["axis"]), "HEAD")
        left = [file for file in card["change"]["files"] if differing is None or file in differing]
        if left:
            track["uncommitted"].append({"loop_id": decided["loop_id"], "files": left, "head": (ring._git(world.repo(track["axis"]), "rev-parse", "HEAD") or "").strip()})
        # The axis is now as good as the run after the change; the run before it is history.
        if after := card.get("nn_after"):
            results, _ = round_card.measured_stages(after, world.axes[track["axis"]]["flow"], world.base, "nn_after")
            before, _ = round_card.measured_stages(card.get("nn") or {}, world.axes[track["axis"]]["flow"], world.base, "nn")
            row["changed"] = sorted(stage for stage, result in results.items() if result != before.get(stage))
            track["seen"] = {**(track["seen"] or {"level": 1}), "stages": {stage: list(result) for stage, result in results.items()}, "log": after["log"], "at": now.isoformat()}
        _end(track, row, layers[0], now)
    else:
        _next_layer(track, world, row, now)


def fail(track: dict[str, Any], world: World, why: str, now: datetime | None = None) -> str:
    """It did not work in development: try again, then the next layer. Nothing held-out was spent."""
    now, turn = now or datetime.now(timezone.utc), track["round"]
    if track["step"] not in ("sharpen", "plan", "change", "compare"):
        raise Blocked("only a sharper scenario, a plan, a change or a comparison can fail; other steps are finished or parked")
    if not why.strip():
        raise Blocked("say what was learned")
    track.pop("job", None)
    card = world.card(track) if (world.base / turn["card"]).is_file() else {}
    layer, tries = _layer_due(track, project_profile.layers(world.axes[track["axis"]]), card)  # as when the plan is left: what was tried is the layer of
    turn.update(layer=layer, tries=tries)  # the card, and the dearer one was not
    stage = (card.get("change") or {}).get("stage") or (track.get("broken") or [None])[0]
    row = {"decision": "dropped in development", "layer": turn["layer"], **({"stage": stage} if stage else {}), **_left_for_later(track, stage), "why": why}
    if track["step"] == "sharpen":
        turn["sharpened"] += 1
        track["history"].append({"round": turn["id"], **row, "layer": "scenario"})
        if turn["sharpened"] >= TRIES:
            axis = world.axes[track["axis"]]
            broken = round_card.first_broken(axis["flow"], {stage: tuple(result) for stage, result in track["seen"]["stages"].items()}, world.ways(track["axis"]))
            if broken:  # what is blind stays blind for now, but this failure can be seen
                track["step"], track["broken"] = "plan", list(broken)
            else:
                _end(track, {"decision": "held", "why": "no sharper scenario was found"}, turn["layer"], now)
        return track["step"]
    turn["tries"] += 1
    if turn["tries"] < TRIES:
        track["history"].append({"round": turn["id"], **row})
        track["step"] = "plan"
    else:
        _next_layer(track, world, row, now)
    return track["step"]


def spread(tracks: Mapping[str, dict[str, Any]], world: World, key: str, now: datetime | None = None) -> list[str]:
    """After a change was taken over: official scores are out of date and the axes that stand on it look again. Returns those."""
    now, last = now or datetime.now(timezone.utc), tracks[key]["history"][-1]
    if last["decision"] not in ("adopt", "fix"):
        return []
    for name in world.axes[key].get("benchmarks") or []:
        if last.get("new_answers") and world.benchmarks[name].get("official") and not world.benchmarks[name].get("resting"):
            world.benchmarks[name]["official_due"] = True
    # A relay is run again when the answers changed, when one of its legs did, or when it was the one that asked; an axis of a project also when a
    # defect of the ground is gone, or when it passed on what was repaired. That no public benchmark is touched says nothing of a relay over a world of our own.
    above, asked = world.above(key), last.get("asked_by") or []
    calls = lambda name: relay.asked(name, asked) or relay.runs_over(world.benchmarks, name, key, last.get("changed") or [])  # noqa: E731
    touched = [name for name in tracks if (calls(name) if relay.is_parent(name) else name in (*above, *asked)) or name in above and last.get("new_answers")]
    for name in touched:
        called_before = bool(tracks[name]["recheck"])  # and has not looked since: three calls are one look
        tracks[name]["recheck"].append({"because": f"{last['loop_id']} in {key}", "since": now.isoformat()})
        if (tracks[name].get("parked") or {}).get("waits_for") == "new-approach":
            tracks[name].pop("parked")  # the ground changed, so what failed may work now
        if not called_before or len(tracks[name].get("around") or []) > ring.AROUND:  # an axis that was stopped for turning in place stays stopped
            ring.looked_again(tracks[name], last["loop_id"], now.date().isoformat())
    return touched


def hand_over(tracks: Mapping[str, dict[str, Any]], world: World, source: str, target: str, what: str, now: datetime | None = None, about: str = "") -> None:
    """Down: a failure whose cause lies in a lower axis becomes a scenario there. Up: an ability no app uses asks the axis above to use it.

    ``about`` names what this axis was itself handed, when that is the reason. Then it is passed on: the axis that has it now makes the check, and
    this one is free for what it finds itself until the repair comes back. A failure remembers where it has been and does not return there."""
    below, above = world.axes[source].get("relies_on") or [], world.above(source)
    if target not in (*below, *above):
        raise Blocked(f"{source} is not connected with {target}; below it: {', '.join(below) or 'nothing'}, above it: {', '.join(above) or 'nothing'}")
    if not what.strip():
        raise Blocked("say what fails or what should be used, so that a check can be made of it")
    if case := relay.names_a_case(what, world.base):
        raise Blocked(f"this names a case of a benchmark ({case}). Say what kind of failure it is; what came down as a kind does not become a case on its way")
    try:
        way = ring.trail(source, tracks[source], target, about)
    except ValueError as error:
        raise Blocked(str(error)) from None
    open_ = [row for row in tracks[source]["inbox"] if row["from"] == about and not row.get("check")]
    if len(open_) > 1:
        raise Blocked(f"{about} asked for {len(open_)} things: {'; '.join(row['what'] for row in open_)}. Make a check of what stays here (loop.py take), and pass the other one on")
    tracks[target]["inbox"].append({"from": source, "what": what, "since": (now or datetime.now(timezone.utc)).isoformat(), "check": None, "trail": way})
    # Of several requests from the same place only the one that was passed on leaves: the one whose trail went with it
    if about and (row := ring.passed_on(tracks[source], about)) is not None:
        for rows in (tracks[source]["inbox"], tracks[source]["round"].get("for") or []):
            rows[:] = [other for other in rows if other is not row]
    if (tracks[target].get("parked") or {}).get("waits_for") == "new-approach":
        tracks[target].pop("parked")


def handed(track: dict[str, Any], world: World, leg: str, axis: str, now: datetime | None = None) -> None:
    """The parent gave the leg that broke first to the axis it belongs to. Its own round is over; it goes on when something comes up from there."""
    key = track["axis"]
    if track["step"] == "plan" and relay.leg_of(world, key, (track.get("broken") or [""])[0]) == leg:
        _end(track, {"decision": "handed down", "stage": track["broken"][0], "to": axis}, track["round"]["layer"], now or datetime.now(timezone.utc))


def uncommitted(world: World, tracks: Mapping[str, dict[str, Any]]) -> list[tuple[str, str, list[str]]]:
    """Axis, decision and files of what was adopted and is in no commit yet. What was merged in the meantime is taken off the tracks,
    also when the same file was changed again since: a commit after the decision holds it."""
    differ = {project: round_card._changed_files(Path(profile["repo"]), "HEAD") for project, profile in world.profiles.items()}
    decided = {row["loop_id"]: str(row.get("created_at") or "") for row in read_loops(world.ledger)}

    def taken_in(repo: Path, file: str, row: Mapping[str, Any]) -> bool:
        since = [f"{row['head']}..HEAD"] if row.get("head") else [f"--since={decided[row['loop_id']]}", "HEAD"] if decided.get(row["loop_id"]) else []
        return bool(since and (ring._git(repo, "log", "-1", "--format=%h", *since, "--", file) or "").strip())

    out = []
    for key, track in tracks.items():
        changed, left = differ.get(key.partition(".")[0]), []
        for row in track["uncommitted"]:
            files = row["files"] if changed is None else [file for file in row["files"] if file in changed and not taken_in(world.repo(key), file, row)]
            left += [{**row, "files": files}] if files else []
        track["uncommitted"] = left
        out += [(key, row["loop_id"], row["files"]) for row in left]
    return out


def look_again(track: dict[str, Any], world: World) -> str:
    """Something changed elsewhere (an app now uses this code, a scenario got sharper): judge anew before anything here is changed."""
    if track["step"] not in ("sharpen", "plan"):
        raise Blocked("only before the change; afterwards finish the round")
    track["step"] = "scenario"
    track.pop("broken", None)
    return track["step"]


def official_state(benchmark: Mapping[str, Any], today: date) -> str:
    """What the project's own full official score allows to say. Never more than that."""
    first = benchmark.get("official")
    if not first:
        return "no official ranking"
    mine = benchmark.get("official_score")
    if not mine or benchmark.get("official_due"):
        return f"score all {first['cases']} cases with the project's program (first place: {first['score']})"
    if mine["cases"] != first["cases"]:
        return f"only {mine['cases']} of {first['cases']} cases are scored; that is no official score"
    if today - date.fromisoformat(first["checked"]) > CHECKED_WITHIN:
        return f"look up the first place again (last on {first['checked']})"
    if mine["score"] > first["score"]:
        return f"{mine['score']} is above the first place {first['score']}: prepare the submission and ask the user"
    return f"{mine['score']}, {first['score'] - mine['score']:.4f} below the first place"


def _open(track: Mapping[str, Any]) -> bool:
    return track["step"] != "scenario" or bool(track.get("job"))


def next_actions(world: World, tracks: Mapping[str, Mapping[str, Any]], harness: list[str], *, now: datetime | None = None) -> list[dict[str, str]]:
    """What to do now, most important first. Never empty.

    ``harness`` is what is wrong with the harness itself: it comes before every project, because a loop that
    does not see right makes the projects worse with confidence.
    """
    now = now or datetime.now(timezone.utc)
    act = [{"kind": "harness", "axis": "-", "do": text} for text in harness]
    if older := ring.behind(world):  # nobody above can be judged while what is below has not come up
        project, other, changed = older[0]
        act.append({"kind": "ring", "axis": project, "do": f"it still names an older {other}; since then {', '.join(changed[:4])} changed: raise its pins, build, then run its scenarios again"})
    known, wait, parked, turns = ring.crates(world), [], [], []
    for project in (*world.profiles, relay.PARENT):
        mine = {key: track for key, track in tracks.items() if key.startswith(project + ".")}
        last = max((track["turn"] or "" for track in mine.values()), default="")
        # One round at a time in a project: the open one, then what was handed over or lost its ground, then what waited longest.
        ready = sorted((key for key, track in mine.items() if not track.get("parked")),
                       key=lambda key: (not _open(mine[key]), not (mine[key]["recheck"] or mine[key]["inbox"]), mine[key]["turn"] or "", list(world.axes).index(key)))
        for key in ready:
            track, state = mine[key], job_state(mine[key].get("job"), now)
            row = {"axis": key, "round": track["round"]["id"], "step": track["step"]}
            if relay.is_parent(key) and (children := relay.waits_for(tracks, key)):
                wait.append({**row, "kind": "waits", "do": f"what it handed down is still with {', '.join(children)}"})
                continue
            if state == "running":
                wait.append({**row, "kind": "running", "do": f"{track['job']['what']} is running ({track['job']['log']}); do not start it again"})
                continue
            if state == "silent":
                act.append({**row, "kind": "restart", "do": f"no output for {track['job']['silent_minutes']} minutes, look at {track['job']['log']} and restart: {track['job']['restart']}"})
            else:
                why = "; ".join([f"again because of {r['because']}" for r in track["recheck"]] + [f"{r['from']} hands over: {r['what']}" for r in track["inbox"]])
                stage, reason = (track.get("broken") or ["", ""])[:2]
                do = ("the job is done, use its result; " if state == "done" else "") + DO[track["step"]] + (f" [{stage + ': ' if stage else ''}{reason}]" if reason else "") + (f" ({why})" if why else "")
                # What others changed is looked at from the bottom of the ring upwards; after that whoever waited longest.
                level = ring.axis_level(world, known, key) if why else 0
                turns.append((not _open(track), not why, level, last, len(turns), {**row, "kind": "step", "do": do}))
            break
        parked += [{"axis": key, "round": track["round"]["id"], "step": track["step"], "kind": "parked",
                    "do": f"waits for {track['parked']['waits_for']}: {track['parked']['why']}"} for key, track in mine.items() if track.get("parked")]
    act.sort(key=lambda row: row["kind"] != "restart")
    act += [{"kind": "official", "axis": bench["axis"], "do": f"{name}: {official_state(bench, now.date())}"} for name, bench in world.benchmarks.items() if bench.get("official_due")]
    act += [row for *_, row in sorted(turns, key=lambda item: item[:5])]
    if not act and not wait:
        idle = [row["axis"] for row in parked if "waits for user" not in row["do"]]
        act.append({"kind": "choose", "axis": "-", "do": "every axis waits: " + ("find another approach for " + idle[0] if idle else "ask the user for what is listed below") + ", or add an axis"})
    return act + wait + parked
