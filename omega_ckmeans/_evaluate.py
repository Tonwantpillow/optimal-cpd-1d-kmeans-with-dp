"""Ω′ of a given partition (Eq. 2 of the CPD paper), computed on the integer grid."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ._grid import build_grid, check_cuts, check_num_labels

# Ω′ and Ω3 are compared after rounding to this many decimals: float noise
# between mathematically equal values is about 1e-16, the smallest genuine
# difference seen is about 6e-5 (docs/analysis/08 section 2.5).
COMPARE_DECIMALS = 12


@dataclass(frozen=True)
class PartitionEvaluation:
    """Ω′ of one partition and everything it was computed from.

    Widths, gaps, γu, γl and σ are in score units.
    """
    cuts: tuple
    N: int                  # number of groups (grades used)
    theta: int              # θ: grades left unused = |L| − N
    Theta: int              # Θ: gaps in <γu, δ1..δ(N−1), γl> not narrower than the widest group
    omega1: float
    omega2: float
    omega3: float
    omega_prime: float
    sigma: float            # sample standard deviation of the group widths
    widths: tuple           # width of each group, top grade first
    gaps: tuple             # gap at each cut, top first
    gamma_u: float
    gamma_l: float
    theta_le_Theta: bool    # the outer rule of docs/analysis/06
    decimals: int           # resolution of the integer grid used


def omega_terms(n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
                Theta, d_min, d_max, scale):
    """(Ω1, Ω2, Ω3, σ) from the summary of a partition; integers are in grid units.

    For a fixed number of groups these few numbers are all Ω′ depends on, which
    is what makes the search in `_search` possible.
    """
    theta = num_labels - n_groups
    if Theta >= 1:
        omega1 = min(max(1.0 - abs(Theta - theta) / Theta, 0.0), 1.0)
    else:
        omega1 = 1.0

    if n_groups >= 3:
        denom = d_max - d_min
        # 0/0 is not defined by the paper; 1 is this project's assumption.
        omega2 = 1.0 if denom == 0 else min(max((sum_cut_gaps - d_min) / denom, 0.0), 1.0)
    else:
        omega2 = 1.0

    if n_groups >= 2:
        # Sample variance of the widths; the numerator is an exact integer.
        numerator = n_groups * sum_sq_widths - sum_widths * sum_widths
        sigma = math.sqrt(numerator / (n_groups * (n_groups - 1))) / scale
        omega3 = 1.0 / (1.0 + sigma)
    else:
        sigma = 0.0
        omega3 = 1.0
    return omega1, omega2, omega3, sigma


def gap_extremes(gaps_sorted, n_groups):
    """Σ of the (N−1) narrowest and of the (N−1) widest gaps between neighbouring scores."""
    m = n_groups - 1
    if m <= 0:
        return 0, 0
    return sum(gaps_sorted[:m]), sum(gaps_sorted[-m:])


def evaluate_on_grid(grid, cuts, num_labels):
    xs = grid.xs
    bounds = [0, *cuts, grid.n]
    n_groups = len(bounds) - 1
    if n_groups > num_labels:
        raise ValueError(f"{n_groups} groups cannot be graded with {num_labels} labels")
    highs = [xs[a] for a in bounds[:-1]]
    lows = [xs[b - 1] for b in bounds[1:]]
    widths = [h - l for h, l in zip(highs, lows)]
    cut_gaps = [lows[i] - highs[i + 1] for i in range(n_groups - 1)]
    widest = max(widths)
    Theta = sum(g >= widest for g in (grid.gamma_u, *cut_gaps, grid.gamma_l))
    theta = num_labels - n_groups
    d_min, d_max = gap_extremes(grid.adjacent_gaps_sorted(), n_groups)
    o1, o2, o3, sigma = omega_terms(
        n_groups, num_labels, sum(widths), sum(w * w for w in widths), sum(cut_gaps),
        Theta, d_min, d_max, grid.scale)
    s = grid.scale
    return PartitionEvaluation(
        cuts=tuple(cuts), N=n_groups, theta=theta, Theta=Theta,
        omega1=o1, omega2=o2, omega3=o3, omega_prime=o1 * o2 * o3, sigma=sigma,
        widths=tuple(w / s for w in widths), gaps=tuple(g / s for g in cut_gaps),
        gamma_u=grid.gamma_u / s, gamma_l=grid.gamma_l / s,
        theta_le_Theta=theta <= Theta, decimals=grid.decimals)


def evaluate_partition(scores, cuts, num_labels, U, L, decimals=None):
    """Ω′ of any contiguous partition of the scores.

    The scores are sorted descending; `cuts` are the positions in that order
    where a new group starts (the convention of `CPDResult.cuts`). A cut may
    separate equal scores, so partitions produced by other methods can be
    evaluated too.

    num_labels : |L|, the number of grades available
    U, L       : highest and lowest possible score
    decimals   : resolution of the integer grid; None finds the smallest of
                 0..4 that represents every score, U and L exactly
    """
    num_labels = check_num_labels(num_labels)
    grid = build_grid(scores, U, L, decimals)
    return evaluate_on_grid(grid, check_cuts(cuts, grid.n), num_labels)
