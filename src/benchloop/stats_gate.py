"""Statistical gates for calibrated judge and loop promotion decisions.

These helpers implement the report's L5/OFFICIAL_LOOP_R requirements:
Rogan-Gladen prevalence correction, pass^k reliability, Holm-Bonferroni
multiple-testing control, paired bootstrap intervals, and Kish effective
sample size.  They are diagnostics, not an official benchmark score.
"""
from __future__ import annotations

import math
import random
from collections.abc import Sequence
from typing import Any


def rogan_gladen_pi_hat(
    observed_rate: float,
    tpr: float,
    tnr: float,
    *,
    n: int | None = None,
) -> dict[str, float | None]:
    """Correct an observed positive rate for judge sensitivity/specificity."""
    if not 0.0 <= observed_rate <= 1.0:
        raise ValueError("observed_rate must be in [0,1]")
    if not 0.0 <= tpr <= 1.0 or not 0.0 <= tnr <= 1.0:
        raise ValueError("tpr/tnr must be in [0,1]")
    youden = tpr + tnr - 1.0
    if youden <= 0:
        raise ValueError("judge has no discriminative power (tpr + tnr <= 1)")
    pi = (observed_rate + tnr - 1.0) / youden
    pi = min(1.0, max(0.0, pi))
    se = None
    if n is not None and n > 0:
        se = math.sqrt(max(pi * (1.0 - pi), 0.0) / n) / abs(youden)
    return {
        "tpr": tpr,
        "tnr": tnr,
        "youden_j": youden,
        "rogan_gladen_pi_hat": pi,
        "se": se,
    }


def pass_hat_k(successes: Sequence[bool], k: int) -> float:
    """Unbiased pass^k: probability all k sampled attempts succeed."""
    n = len(successes)
    if k <= 0:
        raise ValueError("k must be positive")
    if n < k:
        return 0.0
    success_count = sum(1 for item in successes if item)
    if success_count < k:
        return 0.0
    numerator = math.comb(success_count, k)
    denominator = math.comb(n, k)
    return numerator / denominator if denominator else 0.0


def holm_bonferroni(
    p_values: Sequence[float], alpha: float = 0.05
) -> list[dict[str, Any]]:
    """Holm-Bonferroni step-down decisions in original order."""
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0,1)")
    indexed = sorted(enumerate(p_values), key=lambda item: item[1])
    rejected: dict[int, bool] = {}
    running_ok = True
    m = len(indexed)
    for rank, (index, p_value) in enumerate(indexed):
        threshold = alpha / (m - rank)
        if running_ok and p_value <= threshold:
            rejected[index] = True
        else:
            running_ok = False
            rejected[index] = False
    return [
        {
            "index": index,
            "p_value": p_value,
            "threshold": alpha / (m - rank),
            "reject": rejected[index],
        }
        for rank, (index, p_value) in enumerate(indexed)
    ]


def paired_bootstrap_ci(
    baseline: Sequence[float],
    candidate: Sequence[float],
    *,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 20261222,
) -> dict[str, Any]:
    """Percentile bootstrap CI for mean(candidate - baseline)."""
    if len(baseline) != len(candidate):
        raise ValueError("paired samples must have equal length")
    if not baseline:
        raise ValueError("paired samples must not be empty")
    if n_boot <= 0:
        raise ValueError("n_boot must be positive")
    diffs = [float(b) - float(a) for a, b in zip(baseline, candidate)]
    rng = random.Random(seed)
    means = []
    n = len(diffs)
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    low_index = int((alpha / 2.0) * n_boot)
    high_index = min(n_boot - 1, int((1.0 - alpha / 2.0) * n_boot))
    return {
        "n": n,
        "n_boot": n_boot,
        "mean_diff": sum(diffs) / n,
        "ci_low": means[low_index],
        "ci_high": means[high_index],
        "alpha": alpha,
        "seed": seed,
    }


def kish_ess(weights: Sequence[float]) -> float:
    """Kish effective sample size for a weighted set of observations."""
    values = [float(weight) for weight in weights if weight > 0]
    if not values:
        return 0.0
    total = sum(values)
    squared = sum(weight * weight for weight in values)
    return total * total / squared if squared else 0.0


def calibration_weights(
    local_counts: dict[str, int], official_counts: dict[str, int]
) -> dict[str, float]:
    """Post-stratification weight per stratum (official share / local share)."""
    local_total = sum(local_counts.values())
    official_total = sum(official_counts.values())
    if local_total <= 0 or official_total <= 0:
        raise ValueError("counts must be positive")
    weights: dict[str, float] = {}
    for stratum, local_count in local_counts.items():
        if local_count <= 0:
            continue
        official_share = official_counts.get(stratum, 0) / official_total
        local_share = local_count / local_total
        weights[stratum] = official_share / local_share if local_share else 0.0
    return weights


def weighted_rate(values: Sequence[float], weights: Sequence[float]) -> float:
    if len(values) != len(weights):
        raise ValueError("values and weights must have equal length")
    total_weight = sum(weights)
    if total_weight <= 0:
        return 0.0
    return sum(value * weight for value, weight in zip(values, weights)) / total_weight


def judge_calibration(
    observed_rate: float,
    tpr: float,
    tnr: float,
    *,
    n: int | None = None,
) -> dict[str, Any]:
    result = rogan_gladen_pi_hat(observed_rate, tpr, tnr, n=n)
    result["passes_youden_gate"] = (result["youden_j"] or 0.0) >= 0.35
    return result


def statistical_gate(
    *,
    paired_ci: dict[str, Any] | None = None,
    holm: Sequence[dict[str, Any]] | None = None,
    pass_k: float | None = None,
    min_pass_k: float = 0.0,
    calibration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine statistical checks into a promotion gate."""
    checks = {
        "paired_ci_excludes_zero": bool(
            paired_ci
            and (paired_ci["ci_low"] > 0 or paired_ci["ci_high"] < 0)
        ),
        "holm_bonferroni_pass": bool(holm) and all(row["reject"] for row in holm),
        "pass_hat_k": pass_k is not None and pass_k >= min_pass_k,
        "judge_calibration": bool(
            calibration and calibration.get("passes_youden_gate")
        ),
    }
    return {
        "checks": checks,
        "promoted": all(checks.values()),
        "note": "statistical gate only; official score still requires native scorer",
    }