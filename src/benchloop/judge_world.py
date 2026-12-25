"""An N:N world for the judge: comparisons, corpora and traces whose truth is known, because the world made it.

Every condition mixes causes that fool a judge in practice: pages of one site that move together, twelve
languages with few cases each, scores that are only right or wrong, a handful of pages that change a lot. One
comparison may be judged wrong by chance, so a condition is judged by its rate over many worlds of one seed.
"""
from __future__ import annotations

import random
from collections.abc import Callable, Iterable
from typing import Any

LANGUAGES = ("en", "de", "es", "fr", "ja", "pt", "ar", "cs", "it", "ko", "nl", "zh")
WORLDS = 200
MAY_FOOL = 0.05  # an interval of 95% lets 2.5% of the worlds without a gain look like one; the rest is the luck of 200 worlds
HAS_TO_FIND = 0.8


def _clip(x: float) -> float:
    return min(1.0, max(0.0, x))


def _comparison(rng: random.Random, *, gain: float = 0.0, cases: int = 240, kind: str = "smooth", per_site: int = 1,
                worse: dict[str, float] | None = None, sliced: bool = False) -> dict[str, Any]:
    before, after, slice_, group = {}, {}, {}, {}
    site_moves: dict[int, float] = {}
    for n in range(cases):
        name, language, site = f"c{n:04d}", LANGUAGES[n % len(LANGUAGES)], n // per_site
        true = gain + (worse or {}).get(language, 0.0)
        base = 0.35 + 0.3 * rng.random()
        if kind == "right-or-wrong":  # most answers stay as they are
            old = float(rng.random() < 0.6)
            flips = rng.random() < 0.15
            new = float(rng.random() < 0.5 + true / 0.15 / 2) if flips else old
            old = float(rng.random() < 0.5 - true / 0.15 / 2) if flips else old
        else:
            noise = rng.gauss(0, 0.6) if kind == "few-large" and rng.random() < 0.04 else rng.gauss(0, 0.08)
            if per_site > 1:
                noise = noise / 2 + site_moves.setdefault(site, rng.gauss(0, 0.08))
            old, new = base, base + true + noise
        before[name], after[name] = (old, new) if kind == "right-or-wrong" else (_clip(old), new)
        slice_[name], group[name] = language, f"s{site}"
    question: dict[str, Any] = {"ask": "gain", "before": before, "after": after}
    if sliced:
        question["slice"] = slice_
    if per_site > 1:
        question["group"] = group
    return question


def _chosen(rng: random.Random, *, gains: tuple[float, ...], alike: float = 0.0, cases: int = 240, per_site: int = 1) -> dict[str, Any]:
    """Several changes are measured on the same cases and the best looking one is put forward, as it goes in development.

    ``alike`` is the part of the noise that the changes share: ten settings of one rule are not ten different ideas.
    """
    names, sites = [f"c{n:04d}" for n in range(cases)], [n // per_site for n in range(cases)]
    before = {name: 0.35 + 0.3 * rng.random() for name in names}
    common = [rng.gauss(0, 0.08) for _ in names]
    tried = []
    for gain in gains:
        moves: dict[int, float] = {}
        own = [rng.gauss(0, 0.08) if per_site == 1 else rng.gauss(0, 0.08) / 2 + moves.setdefault(site, rng.gauss(0, 0.08)) for site in sites]
        tried.append({name: before[name] + gain + alike ** 0.5 * shared + (1 - alike) ** 0.5 * noise for name, shared, noise in zip(names, common, own)})
    tried.sort(key=lambda after: sum(after.values()), reverse=True)
    question: dict[str, Any] = {"ask": "gain", "before": before, "after": tried[0], "also_tried": tried[1:]}
    if per_site > 1:
        question["group"] = {name: f"s{site}" for name, site in zip(names, sites)}
    return question


def _corpus(rng: random.Random, flaw: str) -> dict[str, Any]:
    docs = [{"id": f"d{n}", "own_ids": [f"NO-{rng.randrange(10**6):06d}"]} for n in range(60)]
    queries = []
    for n in range(80):
        relevant = rng.sample(docs, 1 if flaw == "one-answer" else rng.randint(2, 4))
        text = f"{rng.choice(['which', 'where', 'who', 'when'])} shipment {rng.randrange(10**9)} of the customer"
        if flaw == "names-the-answer" and n % 4 == 0:
            text += " " + " ".join(doc["own_ids"][0] for doc in relevant)
        if flaw == "repeats" and n % 5 == 0 and queries:
            text = queries[0]["text"]
        queries.append({"id": f"q{n}", "text": text, "relevant": [] if flaw == "no-answer" and n == 7 else [doc["id"] for doc in relevant],
                        "template": "t0" if flaw == "one-template" else f"t{n % 6}", "lang": LANGUAGES[n % 12]})
    return {"ask": "corpus", "queries": queries, "docs": docs, "dev_seed": 1, "sealed_seed": 1 if flaw == "shared-seed" else 2}


def _trace(rng: random.Random, flaw: str) -> dict[str, Any]:
    lines = []
    for seq in range(40):
        z = rng.gauss(0, 1)
        lines.append({"seq": seq, "dialect": "logis_sds_v3", "recipe": "sds-v3", "scope_key": "track|primary", "resolved_level": "primary", "min_obs_required": 5,
                      "observed_n": rng.randint(5, 50), "effective_n": 9.0, "peek_live_z": z, "committed_z": z, "drift_z": rng.uniform(-1.5, 1.5), "effective_half_life_ms": None,
                      "decay_shape_5d": None, "tie_kind": "decisive", "assigned_accepted": True, "reject_gate": None, "open_cell_ratio": None, "budget_fallback_full": False,
                      "provenance_in_control": "experience"})
    bad = lines[rng.randrange(40)]
    bad.update({"too-few": {"observed_n": 2}, "other-reading": {"committed_z": bad["peek_live_z"] + 0.5}, "flat-tie": {"tie_kind": "flat"}, "saw-the-truth": {"provenance_in_control": "truth"},
                "over-budget": {"open_cell_ratio": 0.9}}.get(flaw, {}))
    return {"ask": "trace", "lines": lines}


def _steps(rng: random.Random, broken: int | None) -> dict[str, Any]:
    expected = [f"step{n}" for n in range(6)]
    observed: list[str] = []
    for step in expected[:broken]:
        observed += ["detour"] * rng.randint(0, 2) + [step] + [step] * rng.randint(0, 1)
    if broken is not None:  # what comes later may be reached all the same; it does not count
        observed += expected[broken + 1:broken + 3]
    return {"ask": "first_miss", "expected": expected, "observed": observed}


def conditions(seed: int) -> Iterable[tuple[str, str, list[dict[str, Any]], Callable[[list[dict[str, Any]]], bool]]]:
    """(stage, what is checked, the questions, whether the answers are right)."""
    rng = random.Random(seed)

    def rate(answers: list[dict[str, Any]], *verdicts: str) -> float:
        return sum(answer["verdict"] in verdicts for answer in answers) / len(answers)

    def worlds(**how: Any) -> list[dict[str, Any]]:
        return [_comparison(rng, **how) for _ in range(WORLDS)]

    for flaw in ("none", "names-the-answer", "one-answer", "repeats", "one-template", "no-answer", "shared-seed"):
        yield "자료 감사", f"corpus: {flaw}", [_corpus(rng, flaw) for _ in range(10)], lambda a, f=flaw: all((x["verdict"]["verdict"] == "usable") == (f == "none") for x in a)
    for flaw in ("none", "too-few", "other-reading", "flat-tie", "saw-the-truth", "over-budget"):
        yield "통계 감사", f"trace: {flaw}", [_trace(rng, flaw) for _ in range(10)], lambda a, f=flaw: all(x["clean"] == (f == "none") for x in a)
    for name, how in (("no gain", {}), ("no gain, answers right or wrong", {"kind": "right-or-wrong"}), ("no gain, few pages change a lot", {"kind": "few-large"}),
                      ("no gain, ten pages of a site move together", {"per_site": 10})):
        yield "이득의 구간", name, worlds(**how), lambda a: rate(a, "gain") <= MAY_FOOL
    for name, how in (("a gain of 0.02", {"gain": 0.02}), ("a gain of 0.05, answers right or wrong", {"gain": 0.05, "kind": "right-or-wrong", "cases": 600}),
                      ("a gain of 0.05, ten pages of a site move together", {"gain": 0.05, "per_site": 10})):
        yield "이득의 구간", name, worlds(**how), lambda a: rate(a, "gain") >= HAS_TO_FIND
    for name, how in (("the best of ten changes, none has a gain", {"gains": (0.0,) * 10}), ("the best of ten settings of one change without a gain", {"gains": (0.0,) * 10, "alike": 0.8}),
                      ("the best of ten changes without a gain, ten pages of a site move together", {"gains": (0.0,) * 10, "per_site": 10})):
        yield "이득의 구간", name, [_chosen(rng, **how) for _ in range(WORLDS)], lambda a: rate(a, "gain") <= MAY_FOOL
    for name, how in (("the best of ten changes, one has a gain of 0.03", {"gains": (0.03,) + (0.0,) * 9}), ("the best of ten settings of one change with a gain of 0.02", {"gains": (0.02,) * 10, "alike": 0.8})):
        yield "이득의 구간", name, [_chosen(rng, **how) for _ in range(WORLDS)], lambda a: rate(a, "gain") >= HAS_TO_FIND
    yield "이득의 구간", "a loss of 0.02", worlds(gain=-0.02), lambda a: rate(a, "gain") == 0 and rate(a, "worse") >= HAS_TO_FIND
    yield "조각마다 견주기", "a gain of 0.03 in all twelve languages", worlds(gain=0.03, sliced=True), lambda a: rate(a, "gain") >= HAS_TO_FIND
    yield ("조각마다 견주기", "a gain of 0.06 in all twelve languages, few pages change a lot", worlds(gain=0.06, sliced=True, kind="few-large", cases=480),
           lambda a: rate(a, "gain") >= HAS_TO_FIND)
    for language in ("ar", "zh"):
        yield ("조각마다 견주기", f"better by 0.03, but {language} worse by 0.10", worlds(gain=0.03, sliced=True, worse={language: -0.13}),
               lambda a, l=language: sum(any(part["slice"] == l for part in x["worse_slices"]) for x in a) >= HAS_TO_FIND * len(a))
    for fpr in (0.01, 0.05):
        scores = [[rng.gauss(0, 1) for _ in range(400)] for _ in range(WORLDS)]
        questions = [{"ask": "threshold", "scores": [*own, 5.0], "hits": [False] * 400 + [True], "fpr": fpr} for own in scores]
        fresh = [rng.gauss(0, 1) for _ in range(20_000)]
        yield "문턱 정하기", f"lets {fpr:.0%} of new cases through", questions, lambda a, f=fpr: sum(sum(x > y["threshold"] for x in fresh) for y in a) / len(a) / len(fresh) <= f * 1.35
    for broken in (0, 2, 5, None):
        yield "처음 깨진 곳", f"broken at {broken}", [_steps(rng, broken) for _ in range(10)], lambda a, b=broken: all(x["first_miss"] == b for x in a)
