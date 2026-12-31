"""The round card: what has to be understood before a project is changed, checked against the repository.

A round starts from the project's own way of working, not from a benchmark score:

1. run the N:N scenario of the axis with the project's local models (``nn``) and see which stage breaks first;
   a stage that no app ever reaches is broken, whatever its tests say,
2. change that stage inside the code of the axis (``change``), so that an app reaches it,
3. show that the scenario did not get worse (``nn_after``),
4. claim either a ``fix`` (a defect the scenario showed, now covered by a test) or a ``gain`` (the changed
   program itself, without helper models, does better on cases nobody looked at).

Statements in the card are not taken on trust where the repository or a log can be asked. The phases build on
each other: ``plan`` before any code is changed, ``change`` when it is changed and built, ``compare`` when the
scenario and the development cases speak for it, ``decide`` when held-out cases may be looked at, once.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import learned_parts
from .evidence import failed_checks, precise
from .manifest import REPO_ROOT
from .project_profile import PROJECTS, layers
from .scenario_run import LEFT, TOO_MUCH, built_at, sha256

PARENT = "benchmark"  # the level above the projects, see relay.py

PHASES = ("plan", "change", "compare", "decide")
CLAIMS = ("fix", "gain")
OTHER = 0.1  # of the answers of a model; the same code over the same pages differs by less from run to run
A_FEW = 3    # answers: in a run of ten, one that was given otherwise is ten percent
HELPERS = re.compile(r"qwen-?4|deepseek|gpt|claude|gemini|coralbricks|ergo", re.IGNORECASE)
FREEZES = REPO_ROOT / "ledger" / "round_freezes.jsonl"
HOLDOUT_USED = REPO_ROOT / "ledger" / "holdout_used.jsonl"


def measure(result: Mapping[str, Any], log: str) -> tuple[int, int]:
    """Read (passed, total) of one stage out of the log of the run; numbers without a source are refused.

    A stage that is seen in several worlds (lists and detail pages) gives one result for each in ``parts``.
    """
    if result.get("parts"):
        found = [measure(part, log) for part in result["parts"]]
        return sum(passed for passed, _ in found), sum(total for _, total in found)
    if result.get("tests"):
        passed = 0
        for test in result["tests"]:
            found = re.findall(rf"^test (?:\S*::)?{re.escape(test)} \.\.\. (\w+)", log, re.MULTILINE)
            if not found:
                raise ValueError(f"the log has no result for the test {test}")
            passed += set(found) == {"ok"}
        return passed, len(result["tests"])
    quote, passed, total = str(result.get("quote") or "").strip(), result.get("passed"), result.get("total")
    if not quote or quote not in log:
        raise ValueError("give the tests, or passed and total with the line of the log they come from in quote")
    if not (isinstance(passed, int) and isinstance(total, int) and 0 <= passed <= total and total):
        raise ValueError("0 <= passed <= total is needed")
    if not {str(passed), str(total)} <= set(re.findall(r"\d+", quote)):
        raise ValueError("passed and total do not occur in quote")
    if result.get("each"):
        worlds = by_world(result)
        if str(result["each"]) not in log or (sum(right for right, _ in worlds), sum(all_ for _, all_ in worlds)) != (passed, total):
            raise ValueError("each must stand in the log and add up to passed and total")
    failed = failed_checks(result, log)
    if failed is not None and (len(failed) != total - passed or " | ".join(failed) not in log):
        raise ValueError("fails must stand in the log and name as many checks as failed")
    return passed, total


def by_world(result: Mapping[str, Any]) -> list[tuple[int, int]]:
    """Right and all of every world, for stages where the app itself decides what it looks at. Empty when a part does not say so."""
    parts = result.get("parts") or [result]
    if not all(part.get("each") for part in parts):
        return []
    return [(int(right), int(all_)) for part in parts for right, all_ in (world.split("/") for world in str(part["each"]).split())]


def by_chance(gains: list[float]) -> float:
    """How often the sum would be as low as it is if every difference could as well have had the other sign."""
    moved = [gain for gain in gains if gain]
    total, spread = sum(moved), math.sqrt(sum(gain * gain for gain in moved))
    if len(moved) > 14:
        return 0.5 * math.erfc(-total / spread / math.sqrt(2))
    sums = [0.0]
    for gain in moved:
        sums = [s + sign * abs(gain) for s in sums for sign in (1, -1)]
    return sum(s <= total + 1e-12 for s in sums) / len(sums)


def weighed(before: list[tuple[int, int]], after: list[tuple[int, int]]) -> list[float]:
    """The change of every world's share, as much of it as that world can witness. A match with three sounds in it says little of the ears, and counted
    like one with a thousand it called ears worse that had not been touched (-0.047 in 36 matches; all sounds together 0.32 to 0.37; 2026-12-29).
    The weights are those for studies of different sizes (DerSimonian and Laird): one over the chance in the small number and what the worlds differ
    by themselves, so that a long match does not count for all of them either. They come to 1 in the mean."""
    pairs = [(now / total_now - was / total, 1 / total + 1 / total_now) for (was, total), (now, total_now) in zip(before, after) if total and total_now]
    if len(pairs) < 2:
        return [gain for gain, _ in pairs]
    right, asked = (sum(world[side] for world in (*before, *after) if world[1]) for side in (0, 1))
    share = min(max(right / asked, 0.5 / asked), 1 - 0.5 / asked)
    chance = [share * (1 - share) * small for _, small in pairs]
    fixed = [1 / one for one in chance]
    mean = sum(w * gain for w, (gain, _) in zip(fixed, pairs)) / sum(fixed)
    apart = sum(w * (gain - mean) ** 2 for w, (gain, _) in zip(fixed, pairs)) - (len(pairs) - 1)
    between = max(0.0, apart / (sum(fixed) - sum(w * w for w in fixed) / sum(fixed)))
    weights = [1 / (one + between) for one in chance]
    return [gain * weight * len(pairs) / sum(weights) for weight, (gain, _) in zip(weights, pairs)]


def _lost_by_world(before: list[tuple[int, int]], after: list[tuple[int, int]]) -> str:
    """An app that walks by itself sees other things as soon as it acts otherwise, so two runs never have the same checks. Every world is
    compared with itself, by its share. A loss is a sum that chance would seldom make so low (one standard error, as for development
    cases). Two worlds are not enough witnesses for that, whatever they say: more worlds are."""
    if len(before) != len(after):
        return "was not measured in the same worlds"
    if sum(total for _, total in after) < 0.8 * sum(total for _, total in before):
        return "was looked at much less"
    gains = weighed(before, after)
    return f"got worse by {-sum(gains) / len(gains):.4f} in the mean of {len(gains)} worlds" if by_chance(gains) < 0.16 else ""


def measured_stages(part: Any, flow: list[Mapping[str, Any]], base: Path, name: str) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """The results of a scenario run by stage, and what is missing. A model that ran has left a line in the log."""
    if not isinstance(part, Mapping):
        return {}, [f"{name}: run an N:N scenario first and give scenario, command, log and stages"]
    problems = [f"{name}.{key} is missing" for key in ("scenario", "command", "log") if not str(part.get(key) or "").strip()]
    file = base / str(part.get("log") or "?")
    text = file.read_text(encoding="utf-8", errors="replace") if file.is_file() else ""
    if part.get("log") and not text:
        problems.append(f"{name}.log: {part['log']} does not exist or is empty")
    results = part.get("stages") or {}
    names = [stage.get("stage") for stage in flow]
    problems += [f"{name}: {unknown} is not a stage of the flow" for unknown in sorted(set(results) - set(names))]
    out: dict[str, tuple[int, int]] = {}
    written = "\n".join(line for line in text.splitlines() if not line.startswith("no line in "))
    for stage, words in ((stage.get("stage"), stage.get("trace") or []) for stage in flow):
        result = results.get(stage) or {}
        if str(result.get("not_measured") or "").strip():
            continue
        if not result:
            problems.append(f"{name}: {stage} has no result; measure it or say in not_measured why not")
            continue
        refused = str(result.get("refused") or "").strip()  # what an app says that has no such ability: a word of the app, but only for a stage with nothing right
        if words and not any(word in written for word in words) and not (refused and refused in written and result.get("passed") == 0):
            problems.append(f"{name}: {stage}: the app itself wrote nothing about it ({' or '.join(words)}). A function called by a test is not what the app does")
        try:
            out[stage] = measure(result, text)
        except ValueError as error:
            problems.append(f"{name}: {stage}: {error}")
    # A simpler way that steps in answers too, and nobody notices that the real one was not there.
    why = part.get("substitutes") or {}
    problems += [f"{name}: {stage['stage']}: something else took its place ({word}). Put what is missing there, or say in {name}.substitutes why this result counts all the same"
                 for stage in flow for word in stage.get("substitute") or [] if word in written and stage["stage"] in out and not str(why.get(stage["stage"]) or "").strip()]
    if not out:
        problems.append(f"{name}: no stage was measured")
    problems += _check_models(part.get("models"), f"{name}.models")
    problems += [f"{name}.models: nothing in the log shows that {model.get('name')} ran; give the line in seen"
                 for model in part.get("models") or [] if not str(model.get("seen") or "").strip() or model["seen"] not in text]
    return out, problems


def first_broken(flow: list[Mapping[str, Any]], results: Mapping[str, tuple[int, int]], ways: Mapping[str, list[str]]) -> tuple[str, str] | None:
    """The earliest stage that fails a check or that no app reaches, and why. Later failures may only be its consequences."""
    for stage in (s["stage"] for s in flow):
        passed, total = results.get(stage, (0, 0))
        if passed < total:
            return stage, f"{total - passed} of {total} checks fail"
        if not ways.get(stage):
            return stage, "no app gets there"
    return None


def _read_json(base: Path, file: Any) -> dict[str, Any]:
    path = base / str(file)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"": ""}


def _scores(base: Path, pair: Any, name: str) -> tuple[dict[str, float], dict[str, float], list[str]]:
    try:
        old, new = ({str(k): float(v) for k, v in json.loads((base / file).read_text(encoding="utf-8")).items()} for file in pair)
    except (OSError, TypeError, ValueError, AttributeError) as error:
        return {}, {}, [f"{name}: give two score files, before and after ({type(error).__name__})"]
    return old, new, [] if old and set(old) == set(new) else [f"{name}: both files must hold the same cases"]


def _check_dev(dev: Any, base: Path, claim: str) -> list[str]:
    """What was found while looking at cases shrinks on others, so the gain has to show on cases kept aside for that."""
    dev = dev if isinstance(dev, Mapping) else {}
    if claim == "fix" and str(dev.get("unaffected") or "").strip():
        return []
    old, new, problems = _scores(base, dev.get("explore"), "dev.explore") if claim == "gain" else ({}, {}, [])
    old2, new2, more = _scores(base, dev.get("confirm"), "dev.confirm")
    problems += more
    if problems:
        return problems
    if set(old) & set(old2):
        return ["dev.confirm shares cases with dev.explore"]
    gains = {case: new2[case] - old2[case] for case in old2}
    mean = sum(gains.values()) / len(gains)
    # Pages of one site, or one passage in twelve languages, move together: they are one witness, not many.
    together = _read_json(base, dev.get("groups")) if dev.get("groups") else {}
    if together and set(gains) - set(together):
        return ["dev.groups must name the group of every case"]
    sums: dict[str, float] = {}
    for case, gain in gains.items():
        sums[str(together.get(case, case))] = sums.get(str(together.get(case, case)), 0.0) + gain - mean
    error = sum(total ** 2 for total in sums.values()) ** 0.5 / len(gains)
    if claim == "fix":
        return [f"dev.confirm: the benchmark got worse by {-mean:.4f} +- {error:.4f}"] if mean < -error else []
    tried = dev.get("tried")
    if not (isinstance(tried, int) and tried >= 1):
        return ["dev.tried: say how many changes were measured on the cases of dev.confirm before this one was put forward (1 when it was the only one)"]
    # The best of ten changes without a gain looks like a gain one time in five (judge world, 2026-12-25).
    needed = error * (1 + math.sqrt(2 * math.log(tried)))
    if len(gains) < 10 or mean <= needed:
        luck = f"; the luckiest of {tried} changes without a gain comes to {needed:+.4f}" if tried > 1 else ""
        return [f"dev.confirm: {mean:+.4f} +- {error:.4f} on {len(gains)} cases is not a gain{luck}; do not spend held-out cases"]
    return []


def _check_tests(card: Mapping[str, Any], repo: Path, base: Path, changed: set[str]) -> list[str]:
    """A fix stays fixed only if a test of the project, written or changed with it, says so."""
    tests, text = (card.get("change") or {}).get("tests") or [], _log_of(card.get("nn_after"), base)
    sources = [(repo / file).read_text(encoding="utf-8", errors="replace") for file in changed if (repo / file).is_file() and file.endswith((".rs", ".py", ".ts"))]
    out = [] if tests else ["change.tests: name the tests that keep this defect away"]
    for test in tests:
        if not any(re.search(rf"\b{re.escape(test)}\b", source) for source in sources):
            out.append(f"change.tests: {test} is not in a changed file of the project")
        if not re.search(rf"^test (?:\S*::)?{re.escape(test)} \.\.\. ok", text, re.MULTILINE):
            out.append(f"change.tests: the log of nn_after does not show {test} ... ok")
    return out


FIRED = re.compile(r"(?m)^FIRED (.+): (\d+) times in \d+ of \d+ tasks$")


def _check_fired(change: Mapping[str, Any], repo: Path, log: str) -> list[str]:
    """A score can rise while the repaired branch never ran: then it was chance, and the next change is built on it (RSIBench, arXiv 2612.41450, E.2.1:
    33 to 35 of 45 with a branch that no passing run entered, 25 to 22 on the tasks kept aside)."""
    if str(change.get("silent") or "").strip():
        return []
    words = change.get("fires") or []
    if not words:
        return ["change.fires: name what only the changed code writes into the log of the app, or say in change.silent why it leaves no trace and what shows that it ran"]
    sources = [(repo / file).read_text(encoding="utf-8", errors="replace") for file in change.get("files") or [] if (repo / file).is_file()]
    times: Counter[str] = Counter()
    for word, count in FIRED.findall(log):
        times[word] += int(count)
    out = [f"change.fires: {word} is not in a changed file" for word in words if not any(word in source for source in sources)]
    return out + [f"change.fires: {word} was never written in nn_after, so this part of the change did nothing there. Take it out, or put into the scenario what it is for"
                  for word in words if not times[word]]


def _log_of(part: Any, base: Path) -> str:
    log = base / str((part if isinstance(part, Mapping) else {}).get("log") or "?")
    return log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""


def _check_worlds(card: Mapping[str, Any], base: Path) -> list[str]:
    """A stage seen in several worlds is summed; what one world gained must not hide what another one lost."""
    before, after, out = card.get("nn") or {}, card.get("nn_after") or {}, []
    old_log, new_log = _log_of(before, base), _log_of(after, base)
    for stage, result in (before.get("stages") or {}).items():
        changed = (after.get("stages") or {}).get(stage) or {}
        if by_world(result) and by_world(changed):
            continue
        old, new = result.get("parts") or [], changed.get("parts") or []
        if old and len(old) != len(new):
            out.append(f"nn_after: {stage} was not measured in the same worlds")
            continue
        for number, (was, now) in enumerate(zip(old, new), 1):
            (passed, total), (passed_now, total_now) = measure(was, old_log), measure(now, new_log)
            if total_now < total or total_now - passed_now > total - passed:
                out.append(f"nn_after: {stage} got worse in world {number} ({passed}/{total} before, {passed_now}/{total_now} now), whatever the others gained")
    return out


def _newly_broken(card: Mapping[str, Any], base: Path) -> list[str]:
    """What was right before and is wrong now, by name. It is repaired, or the card says in ``nn_after.newly_broken`` why it has to be."""
    after, out = card.get("nn_after") or {}, []
    logs = [_log_of(card.get(run), base) for run in ("nn", "nn_after")]

    def failed(result: Mapping[str, Any], log: str) -> Counter[str] | None:
        try:
            names = failed_checks(result, log)
        except ValueError:  # said already where the stage was measured
            return None
        return None if names is None else Counter(names)

    for stage, result in ((card.get("nn") or {}).get("stages") or {}).items():
        now = (after.get("stages") or {}).get(stage) or {}
        pairs = zip(result.get("parts") or [result], now.get("parts") or [now])
        both = [(failed(was, logs[0]), failed(new, logs[1])) for was, new in pairs]
        lost = [name for was, new in both if was is not None and new is not None for name in (new - was).elements()]
        if lost and not str((after.get("newly_broken") or {}).get(stage) or "").strip():
            out.append(f"nn_after: {stage}: {len(lost)} checks fail that did not fail before, whatever the others gained: {', '.join(lost[:6])}. "
                       "Repair them, or say in nn_after.newly_broken why not")
    return out


def _other_models(card: Mapping[str, Any], base: Path, words: Mapping[str, str]) -> list[str]:
    """A model that came to this machine between the two runs answers in one of them only. Then it is measured together with the change."""
    logs = [_log_of(card.get(run), base) for run in ("nn", "nn_after")]
    return [f"nn_after: {name} answered in only one of the two runs ({word}); run both with the same models" for name, word in words.items() if (word in logs[0]) != (word in logs[1])]


def _other_precision(card: Mapping[str, Any], base: Path, words: Mapping[str, str]) -> list[str]:
    """An app that takes a smaller precision while the graphics card is full gives other answers, and nobody changed the code."""
    if str((card.get("nn_after") or {}).get("other_precision") or "").strip():
        return []
    logs = [_log_of(card.get(run), base) for run in ("nn", "nn_after")]
    out, runs = [], [precise(log) for log in logs]
    told = [{model for _, said in one for model in said} for one in runs]
    for name, log, mine, other in zip(("nn", "nn_after"), logs, told, reversed(told)):  # evidence from before the harness counted this; the runs themselves still say it
        out += [f"{name}: {model} answered, and the evidence does not say how precisely; gather it again" for model in sorted(other - mine) if words.get(model) and words[model] in log]
    # The runs of both evidences stand in the same order. Each is compared, as five that were answered as before hide the sixth; and all of them
    # together, as two answers in every run are few in each and many in all
    pairs = [(run, before, after) for (_, before), (run, after) in zip(*runs)]
    for run, before, after in [*pairs, *([("all runs together", *(_summed(one) for one in runs))] if len(pairs) > 1 else [])]:
        for model in (model for model in before if model in after):
            was, now = sum(before[model].values()), sum(after[model].values())
            for name in dict.fromkeys([*before[model], *after[model]]) if was and now else ():
                old, new = before[model].get(name, 0) / was, after[model].get(name, 0) / now
                if new - old > OTHER and (new - old) * now >= A_FEW:
                    out.append(f"nn_after: {run}: {model} gave {new:.0%} of its answers with {name} and {old:.0%} before. Run it again with the card free, "
                               "or say in nn_after.other_precision why that changes nothing")
    return out


def _summed(runs: Sequence[tuple[str, Mapping[str, Mapping[str, int]]]]) -> dict[str, Counter[str]]:
    out: dict[str, Counter[str]] = {}
    for _, said in runs:
        for model, times in said.items():
            out.setdefault(model, Counter()).update(times)
    return out


def _own_senses(card: Mapping[str, Any], base: Path, told: Mapping[str, Any]) -> list[str]:
    """A rule chosen while a sense was exchanged for the truth is a rule for a player that does not exist. A way to fight earned +2.54 points with
    true eyes and +0.21 +- 0.81 with its own (2026-12-28). ``gather_run.py`` takes no run that was told, so nn and nn_after are its own senses."""
    if not told:
        return []
    chosen, names = (card.get("change") or {}).get("chosen_when_told"), told["senses"]
    if not isinstance(chosen, list) or set(chosen) - set(names):
        return [f"change.chosen_when_told: name the senses that were exchanged for the truth in the runs this change was chosen by ({', '.join(names)}), [] when there was none"]
    if not chosen:
        return []
    before, after = (by_world(((card.get(run) or {}).get("stages") or {}).get(told["earns"]) or {}) for run in ("nn", "nn_after"))
    if not before or len(before) != len(after):
        return [f"change.chosen_when_told: {told['earns']} was not measured in the same worlds with its own senses, one by one (EACH)"]
    gains = [now / total_now - was / total for (was, total), (now, total_now) in zip(before, after) if total and total_now]
    if sum(gains) > 0 and by_chance([-gain for gain in gains]) < 0.16:
        return []
    return [f"change.chosen_when_told: chosen with the truth for {', '.join(chosen)}; with its own senses {told['earns']} moved by {sum(gains) / max(len(gains), 1):+.4f} "
            f"in the mean of {len(gains)} worlds, and chance does that too. Do not take it over"]


def _too_much_left(card: Mapping[str, Any], base: Path) -> list[str]:
    """Only some of the counters looked at what the app leaves on the disk, and not those of the papers, whose runs had filled it."""
    left = max(((int(size), name) for size, name in LEFT.findall(_log_of(card.get("nn_after"), base))), default=(0, ""))
    return [f"nn_after: the app left {left[0]} MB in {left[1]}; find out what it does not clean up"] if left[0] > TOO_MUCH else []


def _red_tests(card: Mapping[str, Any], base: Path) -> list[str]:
    """A test that fails in the evidence is work left undone, whoever broke it: the next one to fail would go unseen."""
    red = re.findall(r"^test (\S+) \.\.\. FAILED", _log_of(card.get("nn_after"), base), re.MULTILINE)
    return [f"nn_after: the test {test} is red; repair it, whoever broke it" for test in dict.fromkeys(red)]


def _tested_also(card: Mapping[str, Any], base: Path, elsewhere: Mapping[str, str]) -> list[str]:
    """Tests that pass with what this machine has can fail where the project is checked, and nobody here would see it."""
    log = _log_of(card.get("nn_after"), base)
    return [f"nn_after: the evidence does not say that the tests pass {where} ({word})" for where, word in elsewhere.items() if word not in log]


def check(card: Mapping[str, Any], phase: str, *, axis: Mapping[str, Any], ways: Mapping[str, list[str]], repo: Path, base: Path,
          freezes: Path = FREEZES) -> list[str]:
    """Return what is missing or wrong; an empty list means the round may go on.

    ``axis`` comes from the profile of the project, ``ways`` says for each of its stages how an app gets there,
    ``repo`` is the checkout of the project and ``base`` the folder that logs and programs are relative to.
    """
    if phase not in PHASES:
        raise ValueError("phase must be one of " + ", ".join(PHASES))
    claim, flow = card.get("claim"), axis["flow"]
    needed = ("round", "axis", "weakness", *(("benchmark", "data", "why_this_benchmark") if claim == "gain" else ()))
    problems = [f"{key} is missing" for key in needed if not str(card.get(key) or "").strip()]
    if card.get("project") not in (*PROJECTS, PARENT):
        problems.append("project must be one of " + ", ".join((*PROJECTS, PARENT)) + "; anything else is a model experiment and is not decided here")
    if claim not in CLAIMS:
        problems.append("claim: 'fix' for a defect the scenario shows, 'gain' for doing better on cases nobody looked at")

    results, missing = measured_stages(card.get("nn"), flow, base, "nn")
    problems += missing
    broken, why = first_broken(flow, results, ways) or ("nothing", "all is well")
    change = card.get("change") or {}
    if change.get("stage") not in [stage["stage"] for stage in flow]:
        problems.append("change.stage must be a stage of the axis")
    elif leg := next((stage.get("leg") for stage in flow if stage["stage"] == change["stage"]), None):
        problems.append(f"change.stage is a leg: the parent changes only how the three are put together. loop.py hand {leg}")
    elif phase == "plan" and change["stage"] != broken and not str(change.get("why_not_first_broken") or "").strip():
        problems.append(f"change.stage is {change['stage']}, but {broken} breaks first ({why}); change that or explain in why_not_first_broken")
    files = [str(file).replace("\\", "/") for file in change.get("files") or []]
    if not files:
        problems.append("change.files is missing")
    for file in files:
        if repo.resolve() not in (repo / file).resolve().parents:
            problems.append(f"change.files: {file} is outside the project")
        elif not file.startswith(tuple(axis["paths"])):
            problems.append(f"change.files: {file} does not belong to this axis; hand the failure to the axis it belongs to")
    if change.get("layer") not in layers(axis):
        problems.append("change.layer must be one of " + ", ".join(layers(axis)))
    if phase == "plan" or problems:
        return problems

    base_commit = str(change.get("base_commit") or "")
    changed = _changed_files(repo, base_commit)
    if changed is None:
        problems.append("change.base_commit: git cannot compare with it")
    else:
        problems += [f"change.files: {file} is the same as in {base_commit}" for file in files if file not in changed]
    if not ways.get(change["stage"]):
        problems.append(f"no app gets to {change['stage']}: only tests or a benchmark would improve. Connect it first")
    if change["layer"] == "distill":
        problems += learned_parts.check(change, base)
    if claim == "gain":
        problems += _check_program(card.get("answers") or {}, repo, base, files)
    if phase == "change" or problems:
        return problems

    after, missing = measured_stages(card.get("nn_after"), flow, base, "nn_after")
    problems += missing
    if (card.get("nn_after") or {}).get("scenario") != (card.get("nn") or {}).get("scenario"):
        problems.append("nn_after must be the same scenario as nn")
    if (card.get("nn_after") or {}).get("log") == (card.get("nn") or {}).get("log"):
        problems.append("nn_after needs its own run and its own log")
    for stage, (passed, total) in results.items():
        worlds = [by_world(((card.get(part) or {}).get("stages") or {}).get(stage) or {}) for part in ("nn", "nn_after")]
        if stage in after and all(worlds):
            problems += [f"nn_after: {stage} {lost}" for lost in [_lost_by_world(*worlds)] if lost]
        elif after.get(stage, (0, 0))[1] < total or after[stage][0] - passed < after[stage][1] - total:
            problems.append(f"nn_after: {stage} got worse or was not measured the same way ({passed}/{total} before)")
    if not missing:
        problems += _check_worlds(card, base) + _newly_broken(card, base)
    problems += _red_tests(card, base) + _other_models(card, base, axis.get("answered_by") or {}) + _other_precision(card, base, axis.get("answered_by") or {}) + _too_much_left(card, base) + _tested_also(card, base, axis.get("tested_also") or {})
    problems += _check_fired(change, repo, _log_of(card.get("nn_after"), base))
    problems += _own_senses(card, base, axis.get("told") or {})
    if change["layer"] == "distill":
        problems += learned_parts.check(change, base, _log_of(card.get("nn_after"), base))
    if claim == "fix":
        problems += _check_tests(card, repo, base, changed or set())
    if claim == "gain" or axis.get("benchmarks"):
        problems += _check_dev(card.get("dev"), base, claim)
    if phase == "compare" or problems or claim == "fix":
        return problems

    freeze = frozen(card, freezes)
    if freeze is None:
        problems.append("freeze the card before the held-out cases are answered (scripts/loop.py freeze)")
    elif freeze["sha256"] != card_hash(card):
        problems.append("the card was changed after it was frozen; start a new round")
    return problems


def _check_program(answers: Mapping[str, Any], repo: Path, base: Path, files: list[str]) -> list[str]:
    """The answers come from the changed project itself and from nothing else."""
    problems, program = [], base / str(answers.get("program") or "")
    if not answers.get("program") or not program.is_file():
        problems.append("answers.program: the program of the project that gave the answers is missing")
    else:
        newest = max(((repo / f).stat().st_mtime for f in files if (repo / f).is_file()), default=0)
        if built_at(program) < newest:
            problems.append("answers.program is older than the changed files; build it again")
        if answers.get("sha256") != sha256(program):
            problems.append("answers.sha256 does not match the program")
    if answers.get("ran_without_helper_keys") is not True:
        problems.append("answers.ran_without_helper_keys must be true")
    return problems + _check_models(answers.get("models"), "answers.models")


def _check_models(models: Any, name: str) -> list[str]:
    if not isinstance(models, list):
        return [f"{name}: list the local models of the project that ran, [] when there was none"]
    problems = []
    for model in models:
        called, path = str(model.get("name") or ""), str(model.get("path") or "")
        if HELPERS.search(called):
            problems.append(f"{name}: {called} helps to develop, it does not answer")
        elif not path or not Path(path).exists():
            problems.append(f"{name}: {called or 'a model'} is not on this machine, so something else answered in its place")
    return problems


def card_hash(card: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(card, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []


def _append(path: Path, row: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _axis_of(card: Mapping[str, Any]) -> str:
    return f"{card.get('project')}.{card.get('axis')}"


def frozen(card: Mapping[str, Any], freezes: Path = FREEZES) -> dict[str, Any] | None:
    """Every axis counts its own rounds, so the number alone names no card."""
    return next((row for row in _rows(freezes) if (row["axis"], row["round"]) == (_axis_of(card), card.get("round"))), None)


def freeze(card: Mapping[str, Any], freezes: Path = FREEZES) -> dict[str, Any]:
    """Write down what will be decided on. A round is frozen once; another try is another round."""
    if frozen(card, freezes):
        raise ValueError(f"{_axis_of(card)} {card['round']} is frozen already; start a new round")
    row = {"axis": _axis_of(card), "round": card["round"], "sha256": card_hash(card), "at": datetime.now(timezone.utc).isoformat()}
    _append(freezes, row)
    return row


def _case(case: str) -> str:
    if match := re.match(r"match \d+\b", case):  # the same island under another level of bots is not a new one
        case = match.group()
    return hashlib.sha256(case.encode("utf-8")).hexdigest()[:12]


def used_before(data: str, cases: Iterable[str], used: Path = HOLDOUT_USED) -> dict[str, int]:
    """How many of the cases already decided something for this data, by decision. The name of the probe does not matter."""
    mine = {_case(str(case)) for case in cases}
    return {row["loop_id"]: n for row in _rows(used) if row["data"] == data and (n := len(mine & set(row["cases"])))}


def mark_used(data: str, cases: Iterable[str], loop_id: str, used: Path = HOLDOUT_USED) -> None:
    _append(used, {"data": data, "loop_id": loop_id, "cases": sorted({_case(str(case)) for case in cases})})


def _changed_files(repo: Path, base_commit: str) -> set[str] | None:
    if not base_commit or base_commit.startswith("-"):
        return None
    out: set[str] = set()
    for command in (["diff", "--name-only", base_commit, "--"], ["ls-files", "--others", "--exclude-standard"]):
        run = subprocess.run(["git", "-C", str(repo), *command], capture_output=True, encoding="utf-8")
        if run.returncode:
            return None
        out.update(run.stdout.splitlines())
    return out
