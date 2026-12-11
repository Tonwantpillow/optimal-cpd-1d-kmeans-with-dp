"""Ω′ of a given partition (Eq. 2 of the CPD paper), computed on the integer grid."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from ._grid import build_grid, check_cuts, check_num_labels

# Reported values are rounded to this many decimals. Comparisons do NOT use it:
# they are exact (see `compare_omega` and `ExactKey`). Rounding to a fixed number
# of decimals only moved the problem to the edge of the rounding and hid
# partitions the search must see.
COMPARE_DECIMALS = 12

_ZERO = Fraction(0)
_ONE = Fraction(1)


@dataclass(frozen=True)
class PartitionEvaluation:
    """Ω′ of one partition and everything it was computed from.

    Widths, gaps, γu, γl, D_min, D_max and σ are in score units.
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
    # Σ of the N−1 narrowest and of the N−1 widest gaps between neighbouring
    # scores (zero gaps between equal scores included): the range Ω2 scales Σδ
    # into. Ω2 uses them only when N >= 3.
    d_min: float
    d_max: float
    theta_le_Theta: bool    # the outer rule: theta <= Theta
    decimals: int           # resolution of the integer grid used
    # Ω′ = exact_a / (1 + √exact_v), both exact. Compare partitions through
    # these (`compare_omega`), never through the rounded floats above.
    exact_a: Fraction = _ZERO
    exact_v: Fraction = _ZERO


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


def exact_terms(n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
                Theta, d_min, d_max, scale):
    """(a, v) of a partition as exact rationals, where Ω′ = a / (1 + √v).

    a = Ω1·Ω2 and v is the sample variance of the group widths in score units.
    Everything that reaches here is an integer on the grid, so both are exact;
    the only irrational part of Ω′ is the square root, which `compare_ratio`
    handles without ever evaluating it.
    """
    theta = num_labels - n_groups
    if Theta >= 1:
        omega1 = min(max(1 - Fraction(abs(Theta - theta), Theta), _ZERO), _ONE)
    else:
        omega1 = _ONE

    if n_groups >= 3 and d_max != d_min:
        omega2 = min(max(Fraction(sum_cut_gaps - d_min, d_max - d_min), _ZERO), _ONE)
    else:
        # 0/0 is not defined by the paper; 1 is this project's assumption.
        omega2 = _ONE

    if n_groups >= 2:
        variance = Fraction(n_groups * sum_sq_widths - sum_widths * sum_widths,
                            n_groups * (n_groups - 1) * scale * scale)
    else:
        variance = _ZERO
    return omega1 * omega2, variance


def _sign(x):
    return (x > 0) - (x < 0)


def compare_ratio(a1, v1, a2, v2):
    """Sign of a1 / (1 + √v1) − a2 / (1 + √v2) for Fractions a >= 0 and v >= 0.

    Exact, and without computing either square root. The difference has the
    same sign as X + Y with X = a1 − a2 and Y = a1 √v2 − a2 √v1. When X and Y
    have the same sign (or either is zero) that sign decides; otherwise the
    larger of |X| and |Y| does, and |X| against |Y| is settled by squaring
    twice, which is where the remaining square root disappears.
    """
    X = a1 - a2
    sx = _sign(X)
    sy = _sign(a1 * a1 * v2 - a2 * a2 * v1)
    if sx == 0 or sy == 0 or sx == sy:
        return sx if sx != 0 else sy
    # X² − Y² = Z + W with W = 2·a1·a2·√(v1·v2) >= 0.
    Z = X * X - a1 * a1 * v2 - a2 * a2 * v1
    W2 = 4 * a1 * a1 * a2 * a2 * v1 * v2
    if Z >= 0:
        bigger_x = 1 if (Z > 0 or W2 > 0) else 0
    else:
        bigger_x = _sign(W2 - Z * Z)
    # |X| > |Y| leaves the sign of X; otherwise the sign of Y, which is −sx.
    return sx * bigger_x


class ExactKey:
    """(Ω′, Ω3) ordered exactly, carrying the floats used for reports.

    Ordered by Ω′ first, then by Ω3: a larger Ω3 is a smaller variance.
    Indexing gives the rounded floats, so `key[0]` is still the reported Ω′.
    """
    __slots__ = ("a", "v", "shown")

    def __init__(self, a, v, shown):
        self.a = a
        self.v = v
        self.shown = shown

    def _cmp(self, other):
        first = compare_ratio(self.a, self.v, other.a, other.v)
        return first if first else _sign(other.v - self.v)

    def __eq__(self, other):
        return self._cmp(other) == 0

    def __ne__(self, other):
        return self._cmp(other) != 0

    def __lt__(self, other):
        return self._cmp(other) < 0

    def __le__(self, other):
        return self._cmp(other) <= 0

    def __gt__(self, other):
        return self._cmp(other) > 0

    def __ge__(self, other):
        return self._cmp(other) >= 0

    def __getitem__(self, i):
        return self.shown[i]

    def __repr__(self):
        return f"ExactKey(omega_prime={self.shown[0]!r}, omega3={self.shown[1]!r})"

    __hash__ = None


def to_float(a, v):
    """Ω′ = a / (1 + √v) as a float, for reporting only."""
    return float(a) / (1.0 + math.sqrt(v))


def exact_key(n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
              Theta, d_min, d_max, scale):
    """The ExactKey of a partition, straight from its summary."""
    a, v = exact_terms(n_groups, num_labels, sum_widths, sum_sq_widths,
                       sum_cut_gaps, Theta, d_min, d_max, scale)
    omega3 = 1.0 / (1.0 + math.sqrt(v))
    shown = (round(to_float(a, v), COMPARE_DECIMALS), round(omega3, COMPARE_DECIMALS))
    return ExactKey(a, v, shown)


def compare_omega(first, second):
    """Sign of Ω′(first) − Ω′(second), exactly; both are PartitionEvaluations."""
    return compare_ratio(first.exact_a, first.exact_v, second.exact_a, second.exact_v)


def gap_extremes(gaps_sorted, n_groups):
    """Σ of the (N−1) narrowest and of the (N−1) widest gaps between neighbouring scores."""
    m = n_groups - 1
    if m <= 0:
        return 0, 0
    return sum(gaps_sorted[:m]), sum(gaps_sorted[-m:])


def partition_geometry(grid, cuts):
    """(width of each group, gap at each cut) of a partition, top first, in grid units."""
    xs = grid.xs
    bounds = [0, *cuts, grid.n]
    highs = [xs[a] for a in bounds[:-1]]
    lows = [xs[b - 1] for b in bounds[1:]]
    widths = [h - l for h, l in zip(highs, lows)]
    cut_gaps = [lows[i] - highs[i + 1] for i in range(len(widths) - 1)]
    return widths, cut_gaps


def evaluate_on_grid(grid, cuts, num_labels):
    n_groups = len(cuts) + 1
    if n_groups > num_labels:
        raise ValueError(f"{n_groups} groups cannot be graded with {num_labels} labels")
    widths, cut_gaps = partition_geometry(grid, cuts)
    widest = max(widths)
    Theta = sum(g >= widest for g in (grid.gamma_u, *cut_gaps, grid.gamma_l))
    theta = num_labels - n_groups
    d_min, d_max = gap_extremes(grid.adjacent_gaps_sorted, n_groups)
    sum_widths = sum(widths)
    sum_sq_widths = sum(w * w for w in widths)
    sum_cut_gaps = sum(cut_gaps)
    o1, o2, o3, sigma = omega_terms(
        n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
        Theta, d_min, d_max, grid.scale)
    a, v = exact_terms(n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
                       Theta, d_min, d_max, grid.scale)
    s = grid.scale
    return PartitionEvaluation(
        cuts=tuple(cuts), N=n_groups, theta=theta, Theta=Theta,
        omega1=o1, omega2=o2, omega3=o3, omega_prime=o1 * o2 * o3, sigma=sigma,
        widths=tuple(w / s for w in widths), gaps=tuple(g / s for g in cut_gaps),
        gamma_u=grid.gamma_u / s, gamma_l=grid.gamma_l / s,
        d_min=d_min / s, d_max=d_max / s,
        theta_le_Theta=theta <= Theta, decimals=grid.decimals,
        exact_a=a, exact_v=v)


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
