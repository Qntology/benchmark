"""What is lost by the choice of the way, and what by the ways themselves.

The parent puts three libraries together, and there is more than one way to do it. For every item it is known afterwards
what each way would have scored. That splits the loss in two, and says who has to repair it:

    the parent     what the best way for every item would have won over the way that was chosen
    the children   what even the best way loses

The best of several ways is also the luckiest, so the parent's part is an upper bound, never a promise.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

NEAR = 0.02  # a way this close to the best one of the item was no wrong choice


def common(scores: Mapping[str, Mapping[str, float]]) -> list[str]:
    """The items every way has answered; a way that left items out may not look better by it."""
    rows = list(scores.values())
    return [case for case in rows[0] if all(case in row for row in rows)] if rows else []


def weigh(scores: Mapping[str, Mapping[str, float]], chosen: str | Mapping[str, str], near: float = NEAR) -> dict[str, Any]:
    """``scores``: way -> item -> score. ``chosen``: one way for all, or the way of every item."""
    if len(scores) < 2:
        raise ValueError("one way leaves nothing to choose; score a second one")
    cases = common(scores)
    if not cases or len(cases) < max(map(len, scores.values())):
        raise ValueError(f"every way has to answer the same items; {len(cases)} are common to all")
    took = {case: chosen if isinstance(chosen, str) else chosen.get(case, "") for case in cases}
    if unknown := sorted({way for way in took.values() if way not in scores}):
        raise ValueError(f"the choice names {', '.join(map(repr, unknown))}; the ways are {', '.join(scores)}")
    best = {case: max(row[case] for row in scores.values()) for case in cases}
    mean = {way: sum(row[case] for case in cases) / len(cases) for way, row in scores.items()}
    single = max(mean, key=lambda way: mean[way])
    got, top = sum(scores[took[case]][case] for case in cases) / len(cases), sum(best.values()) / len(cases)
    wrong = [case for case in cases if best[case] - scores[took[case]][case] > near]
    return {"items": len(cases), "ways": mean, "best_single": single, "chosen": got, "perfect": top, "parent": top - got, "children": 1 - top, "wrong": wrong}


def lines(found: Mapping[str, Any], stage: str, fails: str) -> Sequence[str]:
    """What the counter prints: the stage of the parent with its checks, and whose the loss is."""
    ways = ", ".join(f"{way} {mean:.4f}" for way, mean in found["ways"].items())
    right = found["items"] - len(found["wrong"])
    return [f"STAGE {stage}: {right} of {found['items']} items were given to a way that is as good for them as any",
            fails,
            f"WAYS {ways}",
            f"LOSS chosen {found['chosen']:.4f}, the best way for every item {found['perfect']:.4f}: at most {found['parent']:.4f} is lost by the choice (the parent), "
            f"{found['children']:.4f} by the ways themselves (the children)"]
