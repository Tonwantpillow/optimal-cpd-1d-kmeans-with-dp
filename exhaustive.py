"""Reference answers by trying every partition.

Deliberately independent of the omega_ckmeans package: Ω′ is recomputed here
from the definition, group by group, so the package cannot agree with itself
by construction. The tests, the experiments and the web server's check of
DP-CPD all use it.

Ω′ is compared exactly, like the package but by a separate route: here each
partition is written out and its (a, v) built from the definition, where
Ω′ = a / (1 + √v). `cmp_exact` decides between two of them without ever
taking a square root.

`ranked` lists every partition, so it only suits small data. `best_of` and
`best_allowed` try the same partitions but keep only the best one, which is
how the experiments and the server search larger data.
"""

import statistics
from dataclasses import dataclass
from fractions import Fraction
from itertools import chain, combinations
from math import comb

SCALE = 100          # default: scores with at most two decimals


def set_scale(decimals):
    """Use a grid of `decimals` places (0..4) for the calls that follow that
    are given no `scale` of their own."""
    global SCALE
    if not 0 <= decimals <= 4:
        raise ValueError("decimals must be in 0..4")
    SCALE = 10 ** decimals
    return SCALE


def to_grid(scores, U, L, scale=None):
    scale = SCALE if scale is None else scale
    xs = sorted((round(x * scale) for x in scores), reverse=True)
    return xs, round(U * scale), round(L * scale)


def adjacent_gaps(xs):
    """Gaps between neighbouring scores, ascending; zeros between equal scores."""
    return sorted(a - b for a, b in zip(xs[:-1], xs[1:]))


def _shape(xs, cuts, upper, lower):
    """(width of each group, gap at each cut, Θ) of one partition; xs descending,
    on the integer grid. A group runs from xs[a] down to xs[b - 1]."""
    bounds = [0, *cuts, len(xs)]
    widths = [xs[a] - xs[b - 1] for a, b in zip(bounds[:-1], bounds[1:])]
    cut_gaps = [xs[c - 1] - xs[c] for c in cuts]
    widest = max(widths)
    Theta = sum(gap >= widest for gap in [upper - xs[0], *cut_gaps, xs[-1] - lower])
    return widths, cut_gaps, Theta


def _gap_sums(xs, n_groups, adjacent):
    """(D_min, D_max): Σ of the N−1 narrowest and of the N−1 widest adjacent gaps."""
    adjacent = adjacent_gaps(xs) if adjacent is None else adjacent
    return sum(adjacent[:n_groups - 1]), sum(adjacent[-(n_groups - 1):])


def omega(xs, cuts, num_labels, upper, lower, scale=None, adjacent=None):
    """(Ω1, Ω2, Ω3, θ, Θ) of one partition; xs descending, on the integer grid.

    adjacent : adjacent_gaps(xs), when the caller has it already
    """
    widths, cut_gaps, Theta = _shape(xs, cuts, upper, lower)
    n_groups = len(widths)
    theta = num_labels - n_groups

    o1 = 1.0 if Theta < 1 else min(max(1 - abs(Theta - theta) / Theta, 0.0), 1.0)
    if n_groups >= 3:
        d_min, d_max = _gap_sums(xs, n_groups, adjacent)
        if d_max == d_min:
            o2 = 1.0
        else:
            o2 = min(max((sum(cut_gaps) - d_min) / (d_max - d_min), 0.0), 1.0)
    else:
        o2 = 1.0
    scale = SCALE if scale is None else scale
    o3 = 1.0 / (1.0 + statistics.stdev(widths) / scale) if n_groups >= 2 else 1.0
    return o1, o2, o3, theta, Theta


def exact_omega(xs, cuts, num_labels, upper, lower, scale=None, adjacent=None):
    """(a, v) of one partition as exact Fractions, with Ω′ = a / (1 + √v).

    Written out from the definition, independently of the package: a = Ω1·Ω2
    and v is the sample variance of the group widths in score units.
    adjacent is as in `omega`.
    """
    widths, cut_gaps, Theta = _shape(xs, cuts, upper, lower)
    n_groups = len(widths)
    theta = num_labels - n_groups

    zero, one = Fraction(0), Fraction(1)
    if Theta < 1:
        o1 = one
    else:
        o1 = min(max(1 - Fraction(abs(Theta - theta), Theta), zero), one)
    if n_groups >= 3:
        d_min, d_max = _gap_sums(xs, n_groups, adjacent)
        if d_max == d_min:
            o2 = one
        else:
            o2 = min(max(Fraction(sum(cut_gaps) - d_min, d_max - d_min), zero), one)
    else:
        o2 = one
    if n_groups >= 2:
        scale = SCALE if scale is None else scale
        total = sum(widths)
        v = Fraction(n_groups * sum(w * w for w in widths) - total * total,
                     n_groups * (n_groups - 1) * scale * scale)
    else:
        v = zero
    return o1 * o2, v


def _sign(x):
    return (x > 0) - (x < 0)


def cmp_exact(a1, v1, a2, v2):
    """Sign of a1 / (1 + √v1) − a2 / (1 + √v2), exactly and without square roots."""
    X = a1 - a2
    sx = _sign(X)
    sy = _sign(a1 * a1 * v2 - a2 * a2 * v1)
    if sx == 0 or sy == 0 or sx == sy:
        return sx if sx != 0 else sy
    Z = X * X - a1 * a1 * v2 - a2 * a2 * v1
    W2 = 4 * a1 * a1 * a2 * a2 * v1 * v2
    if Z >= 0:
        bigger_x = 1 if (Z > 0 or W2 > 0) else 0
    else:
        bigger_x = _sign(W2 - Z * Z)
    return sx * bigger_x


class ExactOrder:
    """(Ω′, Ω3) of one partition, ordered exactly; larger Ω3 is a smaller v."""
    __slots__ = ("a", "v")

    def __init__(self, a, v):
        self.a, self.v = a, v

    def _cmp(self, other):
        first = cmp_exact(self.a, self.v, other.a, other.v)
        return first if first else _sign(other.v - self.v)

    def __eq__(self, other):
        return self._cmp(other) == 0

    def __lt__(self, other):
        return self._cmp(other) < 0

    def __gt__(self, other):
        return self._cmp(other) > 0

    def __le__(self, other):
        return self._cmp(other) <= 0

    def __ge__(self, other):
        return self._cmp(other) >= 0

    __hash__ = None


def withinss(xs, cuts):
    bounds = [0, *cuts, len(xs)]
    total = Fraction(0)
    for a, b in zip(bounds[:-1], bounds[1:]):
        g = xs[a:b]
        total += sum(x * x for x in g) - Fraction(sum(g) ** 2, len(g))
    return total


def allowed_cuts(xs):
    """Positions where a cut does not separate equal scores; xs descending."""
    return [c for c in range(1, len(xs)) if xs[c - 1] != xs[c]]


def ranked(scores, n_groups, num_labels, U, L, require_theta_le_Theta):
    """Every allowed partition into n_groups groups that never separates equal scores,
    as (key, cuts, Ω′); the key orders them by the tie rule: higher Ω′, then higher
    Ω3, then lower withinss, then lower cut positions.

    The first element of the key compares (Ω′, Ω3) exactly, so partitions whose
    Ω′ is mathematically equal always tie, whatever route produced them.
    """
    xs, upper, lower = to_grid(scores, U, L)
    out = []
    for cuts in combinations(allowed_cuts(xs), n_groups - 1):
        o1, o2, o3, theta, Theta = omega(xs, cuts, num_labels, upper, lower)
        if require_theta_le_Theta and theta > Theta:
            continue
        a, v = exact_omega(xs, cuts, num_labels, upper, lower)
        key = (ExactOrder(a, v), -withinss(xs, cuts), cuts)
        out.append((key, cuts, o1 * o2 * o3))
    return out


def summarise(candidates):
    """dict(cuts, omega, n_tied, decided_by) of the winner, or None."""
    if not candidates:
        return None
    key, cuts, value = max(candidates, key=lambda t: t[0])
    tied = [t for t in candidates if t[0][0] == key[0]]
    lowest = [t for t in tied if t[0][1] == key[1]]
    if len(tied) == 1:
        decided = "unique"
    else:
        decided = "withinss" if len(lowest) == 1 else "cut_position"
    return dict(cuts=cuts, omega=value, n_tied=len(tied), decided_by=decided)


def best_for_k(scores, k, num_labels, U, L, require_theta_le_Theta=False):
    return summarise(ranked(scores, k, num_labels, U, L, require_theta_le_Theta))


def best_overall(scores, num_labels, U, L):
    """The complete rule: every number of groups 1..|L|, only partitions with θ <= Θ."""
    n_distinct = len(set(scores))
    candidates = []
    for n_groups in range(1, min(num_labels, n_distinct) + 1):
        candidates += ranked(scores, n_groups, num_labels, U, L, True)
    return summarise(candidates)


# --------------------------------------------------------------------------
# Trying every partition without keeping the partitions
# --------------------------------------------------------------------------

# A partition whose Ω′ in floating point is this far below the best seen cannot
# be the answer: the error of that arithmetic is about 1e-15 of the value. Only
# the partitions that survive this filter are compared exactly, which keeps the
# search quick while the decision itself stays exact.
NEAR = 1e-9
# How far apart two partitions can be in floating point and still be decided
# exactly. Counted only to show the filter is not deciding anything by itself.
CLOSE = 1e-12
# How often, in partitions tried, a search reports to its `monitor`.
MONITOR_INTERVAL = 8192


class SearchCancelled(Exception):
    """The `monitor` of a search asked it to stop."""


@dataclass
class Found:
    """What a search keeps of the partitions it tried.

    best  : (key, cuts, Ω′ in floating point) of the best allowed partition by
            the key of `ranked`, or None when none is allowed; key[0] is the
            ExactOrder, whose a and v give Ω′ exactly
    tied  : allowed partitions tied with it on (Ω′, Ω3)
    tried : partitions tried, allowed or not
    close : partitions the filter kept but the exact comparison had to
            separate from the best (only counted when asked for)
    """
    best: tuple = None
    tied: int = 0
    tried: int = 0
    close: int = 0

    def merge(self, other):
        """Found of the two searches together, decided by the same exact
        comparison as inside one, so how the work is split changes nothing."""
        merged = Found(self.best, self.tied, self.tried + other.tried, self.close + other.close)
        if other.best is None:
            return merged
        if merged.best is None or other.best[0][0] > merged.best[0][0]:
            merged.best, merged.tied = other.best, other.tied
        elif other.best[0][0] == merged.best[0][0]:
            merged.tied += other.tied
            if other.best[0] > merged.best[0]:
                merged.best = other.best
        return merged


def best_of(xs, cut_sets, num_labels, upper, lower, scale=None, monitor=None,
            count_close=False):
    """The best allowed partition among `cut_sets`, as a Found.

    xs is descending on the integer grid (see `to_grid`); `cut_sets` yields the
    cuts of each partition to try. Partitions are ordered by the key of
    `ranked`: higher Ω′, then higher Ω3, then lower withinss, then lower cut
    positions.

    monitor : callable(tried) -> bool, called every MONITOR_INTERVAL partitions;
              returning False stops the search with SearchCancelled
    """
    adjacent = adjacent_gaps(xs)    # shared by every partition of these scores
    best, tied, tried = None, 0, 0
    best_float = None
    survivors = []                  # Ω′ in floating point of everything compared exactly
    for cuts in cut_sets:
        tried += 1
        if monitor is not None and tried % MONITOR_INTERVAL == 0 and not monitor(tried):
            raise SearchCancelled(f"search stopped after {tried:,} partitions")
        o1, o2, o3, theta, Theta = omega(xs, cuts, num_labels, upper, lower, scale, adjacent)
        if theta > Theta:                           # the outer rule
            continue
        value = o1 * o2 * o3
        if best_float is not None and value < best_float - NEAR:
            continue                                # too far below to matter
        if count_close:
            survivors.append(value)
        order = ExactOrder(*exact_omega(xs, cuts, num_labels, upper, lower, scale, adjacent))
        key = (order, -withinss(xs, cuts), cuts)
        if best is None or order > best[0][0]:
            best, tied = (key, cuts, value), 1
            best_float = value if best_float is None else max(best_float, value)
        elif order == best[0][0]:
            tied += 1
            if key > best[0]:
                best = (key, cuts, value)
    # Measured from this search's own best.
    close = 0 if best is None else sum(
        1 for v in survivors if CLOSE < abs(best[2] - v) <= NEAR)
    return Found(best, tied, tried, close)


def count_partitions(n_distinct, num_labels):
    """Partitions the complete rule tries: Σ C(n′−1, K−1) over K = 1..min(|L|, n′)."""
    return sum(comb(n_distinct - 1, k - 1)
               for k in range(1, min(num_labels, n_distinct) + 1))


def best_allowed(scores, num_labels, U, L, decimals=None, monitor=None):
    """The answer of `best_overall` without listing every partition.

    decimals : places of the integer grid (0..4); None uses SCALE. Given, the
               search never touches SCALE, so searches can run side by side.
    monitor  : as in `best_of`

    Returns dict(N, cuts, omega, a, v, n_tied, tried), with Ω′ = a / (1 + √v)
    exactly, or None when no partition satisfies θ <= Θ.
    """
    scale = SCALE if decimals is None else 10 ** decimals
    xs, upper, lower = to_grid(scores, U, L, scale)
    allowed = allowed_cuts(xs)
    cut_sets = chain.from_iterable(
        combinations(allowed, n_groups - 1)
        for n_groups in range(1, min(num_labels, len(allowed) + 1) + 1))
    found = best_of(xs, cut_sets, num_labels, upper, lower, scale, monitor)
    if found.best is None:
        return None
    key, cuts, value = found.best
    return dict(N=len(cuts) + 1, cuts=tuple(cuts), omega=value, a=key[0].a, v=key[0].v,
                n_tied=found.tied, tried=found.tried)


def random_small_case(rng):
    """2-12 scores (whole or half points), 1-9 labels, random U and L."""
    n = rng.randint(2, 12)
    kind = rng.choice(["narrow", "int", "even", "dups", "half"])
    if kind == "narrow":
        base = rng.randint(30, 80)
        v = [base + rng.randint(0, 6) for _ in range(n)]
    elif kind == "int":
        v = [rng.randint(10, 99) for _ in range(n)]
    elif kind == "even":
        start, step = rng.randint(10, 40), rng.choice([2, 5, 7])
        v = [start + step * i for i in range(n)]
    elif kind == "dups":
        pool = [rng.randint(20, 95) for _ in range(rng.randint(2, 5))]
        v = [rng.choice(pool) for _ in range(n)]
    else:
        v = [rng.randint(40, 190) / 2 for _ in range(n)]
    num_labels = rng.randint(1, 9)
    # "even" can run past 100; U is never below the highest score (the package refuses that).
    U = rng.choice([max(100, max(v)), max(100, max(v)), max(v), max(v) + rng.randint(0, 30)])
    L = rng.choice([0, 0, min(v), max(0, min(v) - rng.randint(0, 30))])
    return v, num_labels, U, L


def separates_equal_scores(scores, cuts):
    xs = sorted(scores, reverse=True)
    return any(xs[c - 1] == xs[c] for c in cuts)


# --------------------------------------------------------------------------
# Reference answers for the comparison methods (omega_ckmeans.baselines)
# --------------------------------------------------------------------------

def absolute_deviation(xs, cuts):
    """Sum of distances to the group median (the lower middle value of an even group)."""
    bounds = [0, *cuts, len(xs)]
    total = 0
    for a, b in zip(bounds[:-1], bounds[1:]):
        g = xs[a:b]
        median = g[(len(g) - 1) // 2]
        total += sum(abs(x - median) for x in g)
    return total


def _cut_sets(xs, k):
    allowed = [c for c in range(1, len(xs)) if xs[c - 1] != xs[c]]
    return combinations(allowed, k - 1)


def lowest_cost_cuts(xs, k, cost):
    """Cuts of the lowest-cost partition into k groups; equal cost: lower cut positions."""
    best = None
    for cuts in _cut_sets(xs, k):
        key = (cost(xs, cuts), tuple(-c for c in cuts))
        if best is None or key < best[0]:
            best = (key, cuts)
    return None if best is None else best[1]


def widest_gap_cuts(xs, k):
    """Cuts at the k-1 widest gaps; among equally wide choices the smallest sum of
    squared group widths, then the lower cut positions."""
    distinct = sorted(set(xs), reverse=True)
    gaps = sorted((a - b for a, b in zip(distinct[:-1], distinct[1:])), reverse=True)
    target = sorted(gaps[:k - 1])
    best = None
    for cuts in _cut_sets(xs, k):
        if sorted(xs[c - 1] - xs[c] for c in cuts) != target:
            continue
        bounds = [0, *cuts, len(xs)]
        widths = [xs[a] - xs[b - 1] for a, b in zip(bounds[:-1], bounds[1:])]
        key = (sum(w * w for w in widths), tuple(-c for c in cuts))
        if best is None or key < best[0]:
            best = (key, cuts)
    return None if best is None else best[1]
