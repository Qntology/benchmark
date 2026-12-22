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
    m_positive: int | None = None,
    m_negative: int | None = None,
) -> dict[str, Any]:
    """Correct an observed positive rate for judge sensitivity/specificity.

    When ``m_positive``/``m_negative`` (calibration-set counts of known-good
    and known-bad items) are provided, ``se`` uses the first-order delta
    variance including the calibration uncertainty terms:

        Var(p_hat) ~= 1/J^2 * [q(1-q)/n
            + p_hat^2 * se(1-se)/m_positive
            + (1-p_hat)^2 * sp(1-sp)/m_negative]

    Without calibration counts, the historical evaluation-set-only standard
    error is kept for backward compatibility.
    """
    if not 0.0 <= observed_rate <= 1.0:
        raise ValueError("observed_rate must be in [0,1]")
    if not 0.0 <= tpr <= 1.0 or not 0.0 <= tnr <= 1.0:
        raise ValueError("tpr/tnr must be in [0,1]")
    if m_positive is not None and m_positive <= 0:
        raise ValueError("m_positive must be positive")
    if m_negative is not None and m_negative <= 0:
        raise ValueError("m_negative must be positive")
    youden = tpr + tnr - 1.0
    if youden <= 0:
        raise ValueError("judge has no discriminative power (tpr + tnr <= 1)")
    raw_pi = (observed_rate + tnr - 1.0) / youden
    clipped = not (0.0 <= raw_pi <= 1.0)
    pi = min(1.0, max(0.0, raw_pi))
    se = None
    if m_positive is not None or m_negative is not None:
        eval_term = 0.0
        if n is not None and n > 0:
            eval_term = observed_rate * (1.0 - observed_rate) / n
        calibration_term = 0.0
        if m_positive is not None:
            calibration_term += pi * pi * tpr * (1.0 - tpr) / m_positive
        if m_negative is not None:
            calibration_term += (
                (1.0 - pi) * (1.0 - pi) * tnr * (1.0 - tnr) / m_negative
            )
        variance = (eval_term + calibration_term) / (youden * youden)
        se = math.sqrt(max(variance, 0.0))
    elif n is not None and n > 0:
        se = math.sqrt(max(pi * (1.0 - pi), 0.0) / n) / abs(youden)
    return {
        "tpr": tpr,
        "tnr": tnr,
        "youden_j": youden,
        "rogan_gladen_pi_hat": pi,
        "se": se,
        "clipped": clipped,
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
    n_boot: int = 5000,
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


def delta_youden_bootstrap(
    positive_verdicts_a: Sequence[bool],
    negative_verdicts_a: Sequence[bool],
    positive_verdicts_b: Sequence[bool],
    negative_verdicts_b: Sequence[bool],
    *,
    n_boot: int = 5000,
    alpha: float = 0.05,
    seed: int = 20261222,
) -> dict[str, Any]:
    """Bootstrap 95% CI for the cross-generation Youden difference J_A - J_B.

    ``positive_verdicts_*`` are judge verdicts on known-good calibration
    items (pass rate estimates sensitivity ``se``) and ``negative_verdicts_*``
    are verdicts on known-bad items (fail rate estimates specificity ``sp``).
    """
    pos_a = [1.0 if bool(v) else 0.0 for v in positive_verdicts_a]
    neg_a = [0.0 if bool(v) else 1.0 for v in negative_verdicts_a]
    pos_b = [1.0 if bool(v) else 0.0 for v in positive_verdicts_b]
    neg_b = [0.0 if bool(v) else 1.0 for v in negative_verdicts_b]
    if not pos_a or not neg_a or not pos_b or not neg_b:
        raise ValueError("calibration verdict sequences must not be empty")
    if n_boot <= 0:
        raise ValueError("n_boot must be positive")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0,1)")
    n_pos_a, n_neg_a = len(pos_a), len(neg_a)
    n_pos_b, n_neg_b = len(pos_b), len(neg_b)
    se_a = sum(pos_a) / n_pos_a
    sp_a = sum(neg_a) / n_neg_a
    se_b = sum(pos_b) / n_pos_b
    sp_b = sum(neg_b) / n_neg_b
    j_a = se_a + sp_a - 1.0
    j_b = se_b + sp_b - 1.0
    delta = j_a - j_b
    rng = random.Random(seed)
    deltas = []
    for _ in range(n_boot):
        boot_se_a = (
            sum(pos_a[rng.randrange(n_pos_a)] for _ in range(n_pos_a)) / n_pos_a
        )
        boot_sp_a = (
            sum(neg_a[rng.randrange(n_neg_a)] for _ in range(n_neg_a)) / n_neg_a
        )
        boot_se_b = (
            sum(pos_b[rng.randrange(n_pos_b)] for _ in range(n_pos_b)) / n_pos_b
        )
        boot_sp_b = (
            sum(neg_b[rng.randrange(n_neg_b)] for _ in range(n_neg_b)) / n_neg_b
        )
        boot_j_a = boot_se_a + boot_sp_a - 1.0
        boot_j_b = boot_se_b + boot_sp_b - 1.0
        deltas.append(boot_j_a - boot_j_b)
    deltas.sort()
    low_index = int((alpha / 2.0) * n_boot)
    high_index = min(n_boot - 1, int((1.0 - alpha / 2.0) * n_boot))
    ci_low = deltas[low_index]
    ci_high = deltas[high_index]
    return {
        "delta": delta,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "significant": ci_low > 0.0 or ci_high < 0.0,
        "n_boot": n_boot,
        "alpha": alpha,
        "seed": seed,
        "se_a": se_a,
        "sp_a": sp_a,
        "j_a": j_a,
        "se_b": se_b,
        "sp_b": sp_b,
        "j_b": j_b,
    }


def judge_stability_ok(
    youden_j: float,
    delta_j_ci95: Any,
    *,
    min_j: float = 0.50,
) -> bool:
    """Whether shared Rogan-Gladen calibration is stable across generations.

    Returns False when J < ``min_j`` or the 95% delta-J bootstrap CI excludes 0.
    ``delta_j_ci95`` may be a ``(low, high)`` pair, a mapping with
    ``ci_low``/``ci_high`` (e.g. output of :func:`delta_youden_bootstrap`),
    or ``None`` to skip the delta check.
    """
    if youden_j is None or not (youden_j >= min_j):
        return False
    if delta_j_ci95 is None:
        return True
    if isinstance(delta_j_ci95, dict):
        if "ci_low" in delta_j_ci95 and "ci_high" in delta_j_ci95:
            low = float(delta_j_ci95["ci_low"])
            high = float(delta_j_ci95["ci_high"])
        elif "low" in delta_j_ci95 and "high" in delta_j_ci95:
            low = float(delta_j_ci95["low"])
            high = float(delta_j_ci95["high"])
        elif "significant" in delta_j_ci95:
            return not bool(delta_j_ci95["significant"])
        else:
            raise ValueError(
                "delta_j_ci95 mapping needs ci_low/ci_high or significant"
            )
    else:
        values = list(delta_j_ci95)
        if len(values) != 2:
            raise ValueError("delta_j_ci95 must be a (low, high) pair")
        low = float(values[0])
        high = float(values[1])
    if low > high:
        raise ValueError("delta_j_ci95 low must be <= high")
    return not (low > 0.0 or high < 0.0)


def judge_calibration(
    observed_rate: float,
    tpr: float,
    tnr: float,
    *,
    n: int | None = None,
    m_positive: int | None = None,
    m_negative: int | None = None,
) -> dict[str, Any]:
    result = rogan_gladen_pi_hat(
        observed_rate, tpr, tnr, n=n, m_positive=m_positive, m_negative=m_negative
    )
    result["passes_youden_gate"] = (result["youden_j"] or 0.0) >= 0.50
    return result


def _judge_stability_gate(stability: Any) -> bool:
    if stability is None:
        return True
    if isinstance(stability, bool):
        return stability
    if not isinstance(stability, dict):
        return bool(stability)
    if "stable" in stability:
        return bool(stability["stable"])
    if "ok" in stability:
        return bool(stability["ok"])
    youden_j = stability.get("youden_j", stability.get("j"))
    if youden_j is None and "j_a" in stability and "j_b" in stability:
        youden_j = min(float(stability["j_a"]), float(stability["j_b"]))
    if youden_j is not None and not (youden_j >= 0.50):
        return False
    delta_ci = stability.get("delta_j_ci95")
    if delta_ci is None and "ci_low" in stability and "ci_high" in stability:
        delta_ci = (stability["ci_low"], stability["ci_high"])
    if delta_ci is not None:
        if youden_j is None:
            # A delta-J CI alone cannot establish the J >= 0.50 requirement.
            return False
        return judge_stability_ok(
            float(youden_j), delta_ci
        )
    if "significant" in stability:
        return not bool(stability["significant"])
    return youden_j is not None


def statistical_gate(
    *,
    paired_ci: dict[str, Any] | None = None,
    holm: Sequence[dict[str, Any]] | None = None,
    pass_k: float | None = None,
    min_pass_k: float = 0.0,
    calibration: dict[str, Any] | None = None,
    judge_stability: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Combine statistical checks into a promotion gate."""
    checks = {
        "paired_ci_excludes_zero": bool(
            paired_ci and paired_ci["ci_low"] > 0
        ),
        "holm_bonferroni_pass": bool(holm) and all(row["reject"] for row in holm),
        "pass_hat_k": pass_k is not None and pass_k >= min_pass_k,
        "judge_calibration": bool(
            calibration and calibration.get("passes_youden_gate")
        ),
        "judge_stability": _judge_stability_gate(judge_stability),
    }
    return {
        "checks": checks,
        "promoted": all(checks.values()),
        "note": "statistical gate only; official score still requires native scorer",
    }


def evaluate_statistical_gate(evidence: dict[str, Any]) -> dict[str, Any]:
    """Compute the statistical gate block from raw paired-evaluation evidence.

    Expected keys (all optional except that at least one check input should be
    present): ``baseline`` and ``candidate`` per-task score lists, ``p_values``
    for Holm-Bonferroni, ``pass_k`` / ``min_pass_k``, ``calibration`` with
    ``observed_rate``/``tpr``/``tnr`` (plus optional ``n``, ``m_positive``,
    ``m_negative``), and ``judge_stability``.

    This is the automatic pipeline behind the ``statistical_gate`` block that
    ``validate_loop_card`` requires for a promoted L5/OFFICIAL_LOOP_R card.
    """
    baseline = [float(value) for value in (evidence.get("baseline") or [])]
    candidate = [float(value) for value in (evidence.get("candidate") or [])]
    alpha = float(evidence.get("alpha", 0.05))
    paired_ci = None
    if baseline or candidate:
        if len(baseline) != len(candidate) or not baseline:
            raise ValueError("baseline and candidate must be equal-length non-empty lists")
        paired_ci = paired_bootstrap_ci(
            baseline,
            candidate,
            n_boot=int(evidence.get("n_boot", 5000)),
            alpha=alpha,
            seed=int(evidence.get("seed", 20261222)),
        )
    holm = None
    if evidence.get("p_values"):
        holm = holm_bonferroni(evidence["p_values"], alpha=alpha)
    calibration = None
    raw_calibration = evidence.get("calibration")
    if raw_calibration:
        calibration = judge_calibration(
            float(raw_calibration["observed_rate"]),
            float(raw_calibration["tpr"]),
            float(raw_calibration["tnr"]),
            n=raw_calibration.get("n"),
            m_positive=raw_calibration.get("m_positive"),
            m_negative=raw_calibration.get("m_negative"),
        )
    gate = statistical_gate(
        paired_ci=paired_ci,
        holm=holm,
        pass_k=evidence.get("pass_k"),
        min_pass_k=float(evidence.get("min_pass_k", 0.0)),
        calibration=calibration,
        judge_stability=evidence.get("judge_stability"),
    )
    return {
        "paired_bootstrap_ci": paired_ci,
        "holm_bonferroni": holm,
        "calibration": calibration,
        "statistical_gate": gate,
    }
