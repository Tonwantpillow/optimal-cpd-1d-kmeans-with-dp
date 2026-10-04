"""Inner layer: the partition into exactly k groups with the highest Ω′.

Method (docs/analysis/05 section 2), following Ckmeans.1d.dp: build the
partition group by group over the distinct scores, from the top score down.
withinss adds up group by group; Ω′ does not, but for a fixed number of groups
it depends on four quantities only:

    Sd   sum of the gaps at the cuts            adds up cut by cut
    Sp2  sum of the squared group widths        adds up group by group
    W    width of the widest group              a maximum
    c    number of cuts whose gap is >= W       adds up once the range of W is fixed

The possible values of W are split into ranges between consecutive gap values.
Inside one range the set of gaps that are ">= W" never changes, so c adds up
cut by cut. For each range a dynamic programme over the states

    (groups used, last distinct score used, Sd, c, "some group is wider than
     the lower end of the range")

keeps the smallest Sp2. For fixed (Sd, c) Ω1 and Ω2 are fixed and Ω3 only
improves as Sp2 shrinks, so keeping the minimum loses no better partition.

Equal scores are never separated: the search works on distinct scores.

Ties (docs/analysis/07 section 1), in order: higher Ω′, higher Ω3, lower
withinss, lower cut positions (at the first cut that differs, from the top
grade down, the cut at the lower score wins).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from functools import reduce

import numpy as np

from ._evaluate import (COMPARE_DECIMALS, PartitionEvaluation, evaluate_on_grid,
                        gap_extremes, omega_terms)
from ._grid import build_grid, check_num_labels

_UNREACHED = np.iinfo(np.int64).max // 4

# Partitions that tie on (Ω′, Ω3) are listed one by one to apply the rest of
# the tie rule. Beyond this many the search stops with an error; the list is
# never cut short silently.
TIE_LIST_LIMIT = 20000


class TooManyTiedPartitions(RuntimeError):
    """More than TIE_LIST_LIMIT partitions tie on (Ω′, Ω3)."""


@dataclass(frozen=True)
class TieSummary:
    """What the tie rule needs to know about a set of partitions tied on (Ω′, Ω3)."""
    n_tied: int                 # partitions in the set
    withinss: Fraction          # lowest withinss in the set, in squared grid units
    n_lowest_withinss: int      # partitions that reach it
    cuts: tuple                 # among those, the one with the lowest cut positions

    def merge(self, other):
        """Summary of the union of two disjoint sets."""
        if other is None:
            return self
        n = self.n_tied + other.n_tied
        if self.withinss != other.withinss:
            low = self if self.withinss < other.withinss else other
            return TieSummary(n, low.withinss, low.n_lowest_withinss, low.cuts)
        # A lower cut position is a larger index in the descending order.
        return TieSummary(n, self.withinss,
                          self.n_lowest_withinss + other.n_lowest_withinss,
                          max(self.cuts, other.cuts))

    @property
    def decided_by(self):
        if self.n_tied == 1:
            return "unique"
        return "withinss" if self.n_lowest_withinss == 1 else "cut_position"


@dataclass(frozen=True)
class BestForK:
    key: tuple                  # (Ω′, Ω3) rounded to COMPARE_DECIMALS
    ties: TieSummary


@dataclass(frozen=True)
class OptimalPartition:
    """Result of `optimal_partition`."""
    k: int
    cuts: tuple
    evaluation: PartitionEvaluation
    n_tied: int                 # partitions into k groups that tie on (Ω′, Ω3)
    decided_by: str             # "unique", "withinss" or "cut_position"


class Problem:
    """Everything about the data that does not depend on the number of groups."""

    def __init__(self, grid):
        self.grid = grid
        xs = grid.xs
        self.u = grid.distinct()                    # distinct scores, descending
        self.n = len(self.u)
        # g[b-1]: gap at the cut after the first b distinct scores.
        self.g = [hi - lo for hi, lo in zip(self.u[:-1], self.u[1:])]
        # starts[b]: position in xs where distinct score b starts, i.e. the cut
        # that follows the first b distinct scores.
        self.starts = [0] * (self.n + 1)
        b = 0
        for i, x in enumerate(xs):
            if i == 0 or x != xs[i - 1]:
                self.starts[b] = i
                b += 1
        self.starts[self.n] = len(xs)
        self.gaps_sorted = grid.adjacent_gaps_sorted()
        self._sum = [0]
        self._sum_sq = [0]
        for x in xs:
            self._sum.append(self._sum[-1] + x)
            self._sum_sq.append(self._sum_sq[-1] + x * x)

    def group_withinss(self, a, b):
        """Exact withinss of the group made of distinct scores a..b-1 (all their copies)."""
        i, j = self.starts[a], self.starts[b]
        total = self._sum[j] - self._sum[i]
        return (self._sum_sq[j] - self._sum_sq[i]) - Fraction(total * total, j - i)

    def withinss(self, prefix_lengths):
        """Exact withinss of the partition cut after each of the given distinct-prefix lengths."""
        bounds = [0, *prefix_lengths, self.n]
        return sum((self.group_withinss(a, b) for a, b in zip(bounds[:-1], bounds[1:])),
                   Fraction(0))


@dataclass
class _Range:
    """One range (low, high] of the widest group's width, with its filled tables."""
    low: int
    width_limit: int            # no group may be wider than this
    gq: list                    # gap at each cut, in units of the common divisor
    big: list                   # 1 where the gap at the cut is >= every W in the range
    layers: list                # layers[m][b, s, c, f] = smallest Sp2


def _fill_layers(u, k, n_sd, n_c, rng):
    """layers[m][b, s, c, f]: smallest Sp2 over the ways to put the first b distinct
    scores into m groups with Sd = s (in units of the common divisor), c cuts at
    qualifying gaps, and f = 1 when some group is wider than the range's lower end."""
    n = len(u)
    low, limit, gq, big = rng.low, rng.width_limit, rng.gq, rng.big
    shape = (n + 1, n_sd + 1, n_c + 1, 2)
    first = np.full(shape, _UNREACHED, np.int64)
    for b in range(1, n + 1):
        w = u[0] - u[b - 1]
        if w > limit:
            break
        first[b, 0, 0, int(w > low)] = w * w
    layers = [None, first]
    for m in range(2, k + 1):
        cur = np.full(shape, _UNREACHED, np.int64)
        prev = layers[m - 1]
        for b in range(m, n + 1):
            tgt = cur[b]
            for a in range(b - 1, m - 2, -1):       # the last group is distinct scores a..b-1
                w = u[a] - u[b - 1]
                if w > limit:
                    break
                ga, ca = gq[a - 1], big[a - 1]
                if ga > n_sd or ca > n_c:
                    continue
                src = prev[a][:n_sd + 1 - ga, :n_c + 1 - ca, :]
                if w > low:
                    np.minimum(tgt[ga:, ca:, 1],
                               np.minimum(src[..., 0], src[..., 1]) + w * w,
                               out=tgt[ga:, ca:, 1])
                else:
                    np.minimum(tgt[ga:, ca:, :], src + w * w, out=tgt[ga:, ca:, :])
        layers.append(cur)
    rng.layers = layers


def _tied_paths(u, rng, m, b, s, c, f, value):
    """Every way to reach the state with exactly `value` as Sp2, as lists of
    distinct-prefix lengths (the cuts), top cut first."""
    low, limit = rng.low, rng.width_limit
    if m == 1:
        w = u[0] - u[b - 1]
        if s == 0 and c == 0 and w <= limit and int(w > low) == f and w * w == value:
            yield []
        return
    prev = rng.layers[m - 1]
    for a in range(b - 1, m - 2, -1):
        w = u[a] - u[b - 1]
        if w > limit:
            break
        ps, pc = s - rng.gq[a - 1], c - rng.big[a - 1]
        if ps < 0 or pc < 0:
            continue
        if w > low:
            flags = (0, 1) if f == 1 else ()
        else:
            flags = (f,)
        for pf in flags:
            if int(prev[a, ps, pc, pf]) + w * w == value:
                for rest in _tied_paths(u, rng, m - 1, a, ps, pc, pf, value - w * w):
                    yield rest + [a]


def _summarise_tied(problem, rng, k, s, c, value, room):
    """Tie summary of every partition that ends in the final state (s, c) with Sp2 = value.

    `room` is how many more partitions may be listed before the limit is hit.
    """
    summary = None
    listed = 0
    for path in _tied_paths(problem.u, rng, k, problem.n, s, c, 1, value):
        listed += 1
        if listed > room:
            raise TooManyTiedPartitions(
                f"more than {TIE_LIST_LIMIT} partitions tie on (Ω′, Ω3); "
                "refusing to pick from a truncated list")
        one = TieSummary(1, problem.withinss(path), 1,
                         tuple(problem.starts[a] for a in path))
        summary = one.merge(summary)
    return summary


def _key(o1, o2, o3):
    return (round(o1 * o2 * o3, COMPARE_DECIMALS), round(o3, COMPARE_DECIMALS))


def best_for_k(problem, k, num_labels, require_theta_le_Theta):
    """The best (Ω′, Ω3) over partitions into exactly k groups, with its tie summary.

    None when no partition is allowed: k exceeds the number of distinct scores,
    or `require_theta_le_Theta` rules every partition out.
    """
    grid = problem.grid
    u, n, g = problem.u, problem.n, problem.g
    if k > n:
        return None
    span, gu, gl, scale = grid.span, grid.gamma_u, grid.gamma_l, grid.scale
    theta = num_labels - k
    d_min, d_max = gap_extremes(problem.gaps_sorted, k)

    if k == 1:
        Theta = int(gu >= span) + int(gl >= span)
        if require_theta_le_Theta and theta > Theta:
            return None
        o1, o2, o3, _ = omega_terms(1, num_labels, span, span * span, 0, Theta,
                                    d_min, d_max, scale)
        return BestForK(_key(o1, o2, o3), TieSummary(1, problem.withinss([]), 1, ()))

    if k * span * span >= _UNREACHED:
        raise ValueError("the score range is too wide for this grid resolution")

    q = reduce(math.gcd, g)                         # compress the Sd axis
    gq = [x // q for x in g]
    n_sd = sum(sorted(gq, reverse=True)[:k - 1])    # largest possible Sd, in units of q
    # The widest group cannot be narrower than this.
    widest_lower_bound = math.ceil((span - n_sd * q) / k)

    thresholds = sorted(set(g) | {gu, gl})
    best_key, ties = None, None
    for low, high in zip([-1] + thresholds, thresholds + [None]):
        if (high is not None and high < widest_lower_bound) or low >= span:
            continue
        if high is None:                            # W above every gap: nothing qualifies
            big, boundary, limit = [0] * len(g), 0, span
        else:
            big = [int(x >= high) for x in g]
            boundary, limit = int(gu >= high) + int(gl >= high), high
        n_c = min(k - 1, sum(big))
        rng = _Range(low=low, width_limit=limit, gq=gq, big=big, layers=[])
        _fill_layers(u, k, n_sd, n_c, rng)

        final = rng.layers[k][n][:, :, 1]
        for s, c in zip(*(axis.tolist() for axis in np.nonzero(final < _UNREACHED))):
            Theta = boundary + c
            if require_theta_le_Theta and theta > Theta:
                continue
            sp2 = int(final[s, c])
            o1, o2, o3, _ = omega_terms(k, num_labels, span - s * q, sp2, s * q, Theta,
                                        d_min, d_max, scale)
            key = _key(o1, o2, o3)
            if best_key is None or key > best_key:
                best_key, ties = key, None
            if key == best_key:
                room = TIE_LIST_LIMIT - (ties.n_tied if ties else 0)
                ties = _summarise_tied(problem, rng, k, s, c, sp2, room).merge(ties)
    if best_key is None:
        return None
    return BestForK(best_key, ties)


def optimal_partition(scores, k, num_labels, U, L, require_theta_le_Theta=False,
                      decimals=None):
    """The partition into exactly k groups with the highest Ω′.

    Comparable to Ckmeans.1d.dp, which also takes k. Equal scores always stay
    in one group. Ties are resolved by docs/analysis/07 section 1.

    require_theta_le_Theta : only allow partitions with θ <= Θ (the outer rule)

    Returns an OptimalPartition, or None when no partition is allowed.
    """
    num_labels = check_num_labels(num_labels)
    if isinstance(k, bool) or int(k) != k or not 1 <= k <= num_labels:
        raise ValueError("k must be an integer in 1..num_labels")
    grid = build_grid(scores, U, L, decimals)
    found = best_for_k(Problem(grid), int(k), num_labels, require_theta_le_Theta)
    if found is None:
        return None
    ties = found.ties
    return OptimalPartition(
        k=int(k), cuts=ties.cuts,
        evaluation=evaluate_on_grid(grid, ties.cuts, num_labels),
        n_tied=ties.n_tied, decided_by=ties.decided_by)
