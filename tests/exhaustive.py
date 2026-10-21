"""Reference answers by trying every partition.

Deliberately independent of the omega_ckmeans package: Ω′ is recomputed here
from the definition, group by group, so the package cannot agree with itself
by construction. Only usable on small data.

Ω′ is compared exactly, like the package but by a separate route: here each
partition is written out and its (a, v) built from the definition, where
Ω′ = a / (1 + √v). `cmp_exact` decides between two of them without ever
taking a square root.
"""

import statistics
from fractions import Fraction
from itertools import combinations

SCALE = 100          # default: scores with at most two decimals


def set_scale(decimals):
    """Use a grid of `decimals` places (0..4) for the calls that follow."""
    global SCALE
    if not 0 <= decimals <= 4:
        raise ValueError("decimals must be in 0..4")
    SCALE = 10 ** decimals
    return SCALE


def to_grid(scores, U, L):
    xs = sorted((round(x * SCALE) for x in scores), reverse=True)
    return xs, round(U * SCALE), round(L * SCALE)


def omega(xs, cuts, num_labels, upper, lower):
    """(Ω1, Ω2, Ω3, θ, Θ) of one partition; xs descending, on the integer grid."""
    bounds = [0, *cuts, len(xs)]
    groups = [xs[a:b] for a, b in zip(bounds[:-1], bounds[1:])]
    n_groups = len(groups)
    widths = [g[0] - g[-1] for g in groups]
    cut_gaps = [groups[i][-1] - groups[i + 1][0] for i in range(n_groups - 1)]
    widest = max(widths)
    Theta = sum(gap >= widest for gap in [upper - xs[0], *cut_gaps, xs[-1] - lower])
    theta = num_labels - n_groups

    o1 = 1.0 if Theta < 1 else min(max(1 - abs(Theta - theta) / Theta, 0.0), 1.0)
    if n_groups >= 3:
        adjacent = sorted(a - b for a, b in zip(xs[:-1], xs[1:]))
        d_min, d_max = sum(adjacent[:n_groups - 1]), sum(adjacent[-(n_groups - 1):])
        if d_max == d_min:
            o2 = 1.0
        else:
            o2 = min(max((sum(cut_gaps) - d_min) / (d_max - d_min), 0.0), 1.0)
    else:
        o2 = 1.0
    o3 = 1.0 / (1.0 + statistics.stdev(widths) / SCALE) if n_groups >= 2 else 1.0
    return o1, o2, o3, theta, Theta


def exact_omega(xs, cuts, num_labels, upper, lower):
    """(a, v) of one partition as exact Fractions, with Ω′ = a / (1 + √v).

    Written out from the definition, independently of the package: a = Ω1·Ω2
    and v is the sample variance of the group widths in score units.
    """
    bounds = [0, *cuts, len(xs)]
    groups = [xs[a:b] for a, b in zip(bounds[:-1], bounds[1:])]
    n_groups = len(groups)
    widths = [g[0] - g[-1] for g in groups]
    cut_gaps = [groups[i][-1] - groups[i + 1][0] for i in range(n_groups - 1)]
    widest = max(widths)
    Theta = sum(gap >= widest for gap in [upper - xs[0], *cut_gaps, xs[-1] - lower])
    theta = num_labels - n_groups

    zero, one = Fraction(0), Fraction(1)
    if Theta < 1:
        o1 = one
    else:
        o1 = min(max(1 - Fraction(abs(Theta - theta), Theta), zero), one)
    if n_groups >= 3:
        adjacent = sorted(a - b for a, b in zip(xs[:-1], xs[1:]))
        d_min, d_max = sum(adjacent[:n_groups - 1]), sum(adjacent[-(n_groups - 1):])
        if d_max == d_min:
            o2 = one
        else:
            o2 = min(max(Fraction(sum(cut_gaps) - d_min, d_max - d_min), zero), one)
    else:
        o2 = one
    if n_groups >= 2:
        total = sum(widths)
        v = Fraction(n_groups * sum(w * w for w in widths) - total * total,
                     n_groups * (n_groups - 1) * SCALE * SCALE)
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


def ranked(scores, n_groups, num_labels, U, L, require_theta_le_Theta):
    """Every allowed partition into n_groups groups that never separates equal scores,
    as (key, cuts, Ω′); the key orders them by the tie rule: higher Ω′, then higher
    Ω3, then lower withinss, then lower cut positions.

    The first element of the key compares (Ω′, Ω3) exactly, so partitions whose
    Ω′ is mathematically equal always tie, whatever route produced them.
    """
    xs, upper, lower = to_grid(scores, U, L)
    allowed_cuts = [c for c in range(1, len(xs)) if xs[c - 1] != xs[c]]
    out = []
    for cuts in combinations(allowed_cuts, n_groups - 1):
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
