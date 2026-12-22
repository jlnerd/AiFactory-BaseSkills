"""Uncertainty and comparison statistics for ML experiment reports (numpy only).

Say in the report which function produced each number, what varied between runs
(seed, split, data order), and ``n``.
"""

from __future__ import annotations

import itertools
import math
from typing import Callable, Sequence

import numpy as np

# Two-sided 95% Student t critical values for 1..30 degrees of freedom.
_T95 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
        2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
        2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)


def _array(values: Sequence[float], minimum: int = 2) -> np.ndarray:
    data = np.asarray(values, dtype=float)
    if data.ndim != 1 or data.size < minimum:
        raise ValueError(f"need a 1-D sample of at least {minimum} values")
    if not np.isfinite(data).all():
        raise ValueError("sample has NaN or inf: report failed runs, don't average them")
    return data


def t_interval(values: Sequence[float]) -> tuple[float, float, float]:
    """Mean and 95% t interval. Default for few seeds; assumes roughly normal scores."""
    data = _array(values)
    mean = float(data.mean())
    df = data.size - 1
    critical = _T95[df - 1] if df <= len(_T95) else 1.96 + 2.4 / df
    half = critical * float(data.std(ddof=1)) / math.sqrt(data.size)
    return mean, mean - half, mean + half


def iqm(values: Sequence[float]) -> float:
    """Interquartile mean: mean of the middle 50% (Agarwal et al., 2021)."""
    data = np.sort(_array(values, 1))
    cut = data.size // 4
    return float(data[cut:data.size - cut].mean())


def bootstrap_ci(
    values: Sequence[float],
    statistic: Callable[[np.ndarray], float] = np.mean,
    *,
    n_boot: int = 10_000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Estimate and percentile bootstrap interval.

    Percentile intervals are too narrow for very small samples: below about 10
    values prefer ``t_interval`` and show the individual runs.
    """
    data = _array(values)
    rng = np.random.default_rng(seed)
    resamples = data[rng.integers(0, data.size, size=(n_boot, data.size))]
    stats = np.array([statistic(row) for row in resamples])
    low, high = np.quantile(stats, [alpha / 2, 1 - alpha / 2])
    return float(statistic(data)), float(low), float(high)


def paired_difference(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    """Mean of ``a - b`` with a 95% t interval; ``a[i]`` and ``b[i]`` share a seed/split."""
    first, second = _array(a), _array(b)
    if first.size != second.size:
        raise ValueError("paired samples must have the same length")
    return t_interval(first - second)


def corrected_resampled_interval(
    values: Sequence[float], n_train: int, n_test: int
) -> tuple[float, float, float]:
    """Mean and 95% interval for scores from repeated random splits of ONE dataset.

    Repeated splits share examples, so the runs are not independent and
    ``t_interval`` is too narrow. Nadeau and Bengio's correction replaces the
    variance of the mean, s^2 / n, with s^2 * (1 / n + n_test / n_train). Pass
    paired differences to compare two methods. ``n_train`` is the number of
    examples the final model was fitted on.
    """
    data = _array(values)
    if n_train <= 0 or n_test <= 0:
        raise ValueError("n_train and n_test must be positive")
    mean, _, high = t_interval(data)
    half = (high - mean) * math.sqrt(1 + data.size * n_test / n_train)
    return mean, mean - half, mean + half


def _t_two_sided_p(t: float, df: int) -> float:
    """Two-sided Student t p-value: with x = sqrt(df) tan(a), the density is cos(a)^(df-1)."""
    def area(low: float) -> float:
        angle = np.linspace(low, math.pi / 2, 20_001)
        y = np.cos(angle) ** (df - 1)
        return float((y[1:] + y[:-1]).sum() * (angle[1] - angle[0]) / 2)

    return area(math.atan(abs(t) / math.sqrt(df))) / area(0.0)


def corrected_resampled_test(differences: Sequence[float], n_train: int, n_test: int) -> float:
    """Two-sided p-value for a mean paired difference over repeated random splits.

    Same correction as ``corrected_resampled_interval``, with n - 1 degrees of freedom.
    """
    data = _array(differences)
    if n_train <= 0 or n_test <= 0:
        raise ValueError("n_train and n_test must be positive")
    mean = float(data.mean())
    error = math.sqrt(float(data.var(ddof=1)) * (1 / data.size + n_test / n_train))
    if error == 0:
        return 1.0 if mean == 0 else 0.0
    return _t_two_sided_p(mean / error, data.size - 1)


def sign_flip_test(a: Sequence[float], b: Sequence[float], *, n_perm: int = 20_000, seed: int = 0) -> float:
    """Two-sided paired permutation p-value for the mean difference.

    Exact up to 16 pairs. With n pairs the smallest possible p is 2 / 2**n, so
    fewer than 6 pairs can never reach p < 0.05.
    """
    diff = _array(a) - _array(b)
    observed = abs(diff.mean())
    tolerance = observed - 1e-12
    if diff.size <= 16:
        signs = np.array(list(itertools.product((1.0, -1.0), repeat=diff.size)))
        return float(np.mean(np.abs(signs @ diff) / diff.size >= tolerance))
    rng = np.random.default_rng(seed)
    signs = rng.choice((1.0, -1.0), size=(n_perm, diff.size))
    hits = int(np.sum(np.abs(signs @ diff) / diff.size >= tolerance))
    return (hits + 1) / (n_perm + 1)


def probability_of_improvement(a: Sequence[float], b: Sequence[float]) -> float:
    """P(a random run of A beats a random run of B), ties counting half."""
    first, second = _array(a, 1), _array(b, 1)
    wins = (first[:, None] > second[None, :]).mean()
    ties = (first[:, None] == second[None, :]).mean()
    return float(wins + 0.5 * ties)


def wilson_interval(successes: int, total: int, z: float = 1.959964) -> tuple[float, float, float]:
    """Proportion with a 95% Wilson interval: test-set sampling noise for one model."""
    if total <= 0 or not 0 <= successes <= total:
        raise ValueError("need 0 <= successes <= total and total > 0")
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return p, max(0.0, centre - half), min(1.0, centre + half)


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, in the input order."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, (len(p_values) - rank) * p_values[index])
        adjusted[index] = min(1.0, running)
    return adjusted
