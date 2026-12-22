#!/usr/bin/env python3
"""Build a site-disjoint dev/val/sealed_local_holdout split for the 158 reviewed tasks.

The split is deterministic and never mixes websites across partitions.  It is a
local calibration artifact only; it does not create an official train/test split.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.stats_gate import calibration_weights  # noqa: E402

SUITE = ROOT / "suites" / "online-mind2web"
SCENARIOS = SUITE / "local_scenarios.json"
OUT = SUITE / "local_split_v1.json"
TARGETS = {"dev": 48, "val": 50, "sealed_local_holdout": 60}
OFFICIAL_COUNTS = {"easy": 83, "medium": 143, "hard": 74}


def _subset_sum(groups: list[tuple[str, list[str]]], target: int) -> list[int] | None:
    """Return group indices summing to target, or None (deterministic DP)."""
    reachable: dict[int, list[int]] = {0: []}
    for index, (_, task_ids) in enumerate(groups):
        size = len(task_ids)
        for total in sorted(list(reachable.keys()), reverse=True):
            if total + size > target or total + size in reachable:
                continue
            reachable[total + size] = [*reachable[total], index]
    return reachable.get(target)


def build_split() -> dict:
    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))["scenarios"]
    by_website: dict[str, list[str]] = defaultdict(list)
    for scenario in scenarios:
        by_website[scenario.get("website") or "unknown"].append(scenario["task_id"])
    groups = sorted(by_website.items(), key=lambda item: (-len(item[1]), item[0]))

    dev_indices = _subset_sum(groups, TARGETS["dev"])
    if dev_indices is None:
        raise SystemExit("cannot form dev split")
    dev_set = set(dev_indices)
    remaining = [group for index, group in enumerate(groups) if index not in dev_set]
    val_indices = _subset_sum(remaining, TARGETS["val"])
    if val_indices is None:
        raise SystemExit("cannot form val split")
    val_set = set(val_indices)

    splits = {"dev": [], "val": [], "sealed_local_holdout": []}
    split_sites = {"dev": [], "val": [], "sealed_local_holdout": []}
    for index in dev_indices:
        site, task_ids = groups[index]
        split_sites["dev"].append(site)
        splits["dev"].extend(task_ids)
    for index in val_indices:
        site, task_ids = remaining[index]
        split_sites["val"].append(site)
        splits["val"].extend(task_ids)
    for index, (site, task_ids) in enumerate(remaining):
        if index in val_set:
            continue
        split_sites["sealed_local_holdout"].append(site)
        splits["sealed_local_holdout"].extend(task_ids)

    local_counts = {"easy": 0, "medium": 0, "hard": 0}
    for scenario in scenarios:
        local_counts[scenario["difficulty"]] += 1
    weights = calibration_weights(local_counts, OFFICIAL_COUNTS)

    document = {
        "schema": "online_mind2web_local_split_v1",
        "suite": "online-mind2web",
        "official": False,
        "official_score": None,
        "method": "site-disjoint subset-sum DP; deterministic website ordering",
        "seed": 20261222,
        "targets": TARGETS,
        "counts": {name: len(ids) for name, ids in splits.items()},
        "website_counts": {name: len(sites) for name, sites in split_sites.items()},
        "weights": weights,
        "splits": splits,
        "websites": split_sites,
        "note": (
            "Local calibration split only. Sites never overlap across partitions. "
            "Weights are official 83:143:74 / reviewed local 66:80:12."
        ),
    }
    # Hard invariants.
    assert sum(document["counts"].values()) == len(scenarios)
    assert set(splits["dev"]).isdisjoint(splits["val"])
    assert set(splits["dev"]).isdisjoint(splits["sealed_local_holdout"])
    assert set(splits["val"]).isdisjoint(splits["sealed_local_holdout"])
    assert set(split_sites["dev"]).isdisjoint(split_sites["val"])
    assert set(split_sites["dev"]).isdisjoint(split_sites["sealed_local_holdout"])
    assert set(split_sites["val"]).isdisjoint(split_sites["sealed_local_holdout"])
    return document


def main() -> None:
    document = build_split()
    OUT.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {OUT}: "
        + ", ".join(f"{name}={count}" for name, count in document["counts"].items())
        + f", websites={document['website_counts']}"
    )


if __name__ == "__main__":
    main()