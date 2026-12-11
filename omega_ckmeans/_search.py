"""Inner layer: the partition into exactly k groups with the highest Ω′.

Method, following Ckmeans.1d.dp: build the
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

Ties, in order: higher Ω′, higher Ω3, lower
withinss, lower cut positions (at the first cut that differs, from the top
grade down, the cut at the lower score wins). The partitions that tie on
(Ω′, Ω3) are never listed: the choice among them, and their number, are
computed on the graph of the states that reach the best value.

(Ω′, Ω3) is compared exactly, never as rounded floats:
values that are mathematically equal always compare equal, whichever number of
groups they came from.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from functools import reduce

import numpy as np

from ._evaluate import (ExactKey, PartitionEvaluation, compare_ratio,
                        evaluate_on_grid, exact_key, gap_extremes)
from ._grid import build_grid, check_num_labels

_UNREACHED = np.iinfo(np.int64).max // 4
# A final state whose Ω′ in floating point is this far below the best so far
# cannot be the best: that arithmetic is off by about 1e-15 of the value. Only
# the states this filter keeps are compared exactly, so the decisions stay exact.
_NEAR = 1e-9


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
    key: ExactKey               # (Ω′, Ω3) ordered exactly; key[0], key[1] are floats
    ties: TieSummary
    # Final states (low, high, s, c) whose Ω′ equals the best Ω′ for this k,
    # whatever their Ω3: enough to list every such partition later by
    # refilling only these ranges (`iter_partitions`).
    omega_states: tuple = ()
    # Partitions through omega_states, when they were counted (count_omega_paths).
    omega_paths: int = 0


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
        self.gaps_sorted = grid.adjacent_gaps_sorted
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
    max_width: int            # no group may be wider than this
    gq: list                    # gap at each cut, in units of the common divisor
    big: list                   # 1 where the gap at the cut is >= every W in the range
    layers: list                # layers[m][b, s, c, f] = smallest Sp2


def _fill_layers(u, k, n_sd, n_c, reach_sd, rng):
    """layers[m][b, s, c, f]: smallest Sp2 over the ways to put the first b distinct
    scores into m groups with Sd = s (in units of the common divisor), c cuts at
    qualifying gaps, and f = 1 when some group is wider than the range's lower end.

    reach_sd[m] is the largest Sd that m groups can have. Entries past it, and
    past c = m - 1, stay unreached, so they are never read: this is what lets
    the layers of every m <= k come from one fill of the range.
    """
    n = len(u)
    low, max_width, gq, big = rng.low, rng.max_width, rng.gq, rng.big
    shape = (n + 1, n_sd + 1, n_c + 1, 2)
    first = np.full(shape, _UNREACHED, np.int64)
    for b in range(1, n + 1):
        w = u[0] - u[b - 1]
        if w > max_width:
            break
        first[b, 0, 0, int(w > low)] = w * w
    layers = [None, first]
    for m in range(2, k + 1):
        cur = np.full(shape, _UNREACHED, np.int64)
        prev = layers[m - 1]
        # A last group wider than the range's lower end sets the flag whatever
        # it was: the smaller of the two flags one group earlier, once per layer.
        either = np.minimum(prev[..., 0], prev[..., 1])
        for b in range(m, n + 1):
            tgt = cur[b]
            for a in range(b - 1, m - 2, -1):       # the last group is distinct scores a..b-1
                w = u[a] - u[b - 1]
                if w > max_width:
                    break
                ga, ca = gq[a - 1], big[a - 1]
                if ga > n_sd or ca > n_c:
                    continue
                # Only what m - 1 groups can reach, and what still fits.
                s_end = min(reach_sd[m - 1], n_sd - ga) + 1
                c_end = min(m - 2, n_c - ca) + 1
                if w > low:
                    np.minimum(tgt[ga:ga + s_end, ca:ca + c_end, 1],
                               either[a, :s_end, :c_end] + w * w,
                               out=tgt[ga:ga + s_end, ca:ca + c_end, 1])
                else:
                    np.minimum(tgt[ga:ga + s_end, ca:ca + c_end, :],
                               prev[a, :s_end, :c_end, :] + w * w,
                               out=tgt[ga:ga + s_end, ca:ca + c_end, :])
        layers.append(cur)
    rng.layers = layers


def _predecessors(problem, rng, m, b, s, c, f):
    """The states one group earlier on a path that reaches state (m, b, s, c, f)
    with its stored smallest Sp2, as (a, s, c, f): the last group is distinct
    scores a..b-1. m >= 2.

    The order is fixed (a from b - 1 down, flag 0 before 1): partitions are
    listed in it.
    """
    u = problem.u
    value = int(rng.layers[m][b, s, c, f])
    prev = rng.layers[m - 1]
    for a in range(b - 1, m - 2, -1):
        w = u[a] - u[b - 1]
        if w > rng.max_width:
            break
        ps, pc = s - rng.gq[a - 1], c - rng.big[a - 1]
        if ps < 0 or pc < 0:
            continue
        # A group wider than the range's lower end sets the flag, whatever it was before.
        flags = ((0, 1) if f == 1 else ()) if w > rng.low else (f,)
        for pf in flags:
            if int(prev[a, ps, pc, pf]) + w * w == value:
                yield a, ps, pc, pf


def _summarise_tied(problem, rng, k, s, c, memo=None):
    """Tie summary of every partition that ends in the final state (s, c) with the
    smallest Sp2, without listing them.

    The partitions are the paths through the states whose stored Sp2 is reached
    exactly. withinss adds up group by group, so the summary of a state follows
    from the summaries of the states one group earlier: the number of paths adds
    up, the lowest withinss is a minimum, and among the paths that reach it the
    one with the lowest cut positions is kept (cuts are compared from the top
    grade down, so a longer path inherits the order of its beginning).

    The summary of a state depends only on the paths that lead to it, so one
    `memo` serves every final state and every k of the same filled range.
    """
    starts = problem.starts
    memo = {} if memo is None else memo

    def reach(m, b, s, c, f):
        # (paths, lowest withinss, paths that reach it, cuts of the chosen one)
        state = (m, b, s, c, f)
        if state in memo:
            return memo[state]
        if m == 1:
            out = (1, problem.group_withinss(0, b), 1, ())
        else:
            paths, lowest, at_lowest, chosen = 0, None, 0, None
            for a, ps, pc, pf in _predecessors(problem, rng, m, b, s, c, f):
                n, ss, n_low, cuts = reach(m - 1, a, ps, pc, pf)
                paths += n
                ss = ss + problem.group_withinss(a, b)
                cuts = cuts + (starts[a],)
                if lowest is None or ss < lowest:
                    lowest, at_lowest, chosen = ss, n_low, cuts
                elif ss == lowest:
                    at_lowest += n_low
                    # A lower cut position is a larger index in the descending order.
                    chosen = max(chosen, cuts)
            out = (paths, lowest, at_lowest, chosen)
        memo[state] = out
        return out

    return TieSummary(*reach(k, problem.n, s, c, 1))


class _Best:
    """The best (Ω′, Ω3) for one k over the final states offered so far, with its
    tie summary and the states that reach its Ω′.

    States are offered range by range. The ones tied with the best are only
    summarised when their range is closed, so a best that a later state of the
    same range beats costs nothing.
    """

    def __init__(self, count_omega_paths=False):
        self.key = None
        self.ties = None
        self.omega_states = []          # (low, high, s, c) with the best Ω′, any Ω3
        self.omega_paths = 0            # partitions through the closed ones
        self.count_omega_paths = count_omega_paths
        self._tied = []                 # (s, c) of this range tied on (Ω′, Ω3)
        self._omega = []                # (s, c) of this range with the best Ω′

    def floor(self):
        """Ω′ in floating point below which a state cannot change anything."""
        return -math.inf if self.key is None else self.key[0] - _NEAR

    def offer(self, key, low, high, s, c):
        if self.key is None or key > self.key:
            if self.key is None or compare_ratio(key.a, key.v, self.key.a, self.key.v) > 0:
                # A strictly higher Ω′, not only Ω3.
                self.omega_states, self.omega_paths, self._omega = [], 0, []
            self.key, self.ties, self._tied = key, None, []
        if key == self.key:
            self._tied.append((s, c))
        if compare_ratio(key.a, key.v, self.key.a, self.key.v) == 0:
            self.omega_states.append((low, high, s, c))
            self._omega.append((s, c))

    def close_range(self, problem, rng, k, memo):
        for s, c in self._tied:
            self.ties = _summarise_tied(problem, rng, k, s, c, memo).merge(self.ties)
        if self.count_omega_paths:
            self.omega_paths += sum(_summarise_tied(problem, rng, k, s, c, memo).n_tied
                                    for s, c in self._omega)
        self._tied, self._omega = [], []

    def result(self):
        if self.key is None:
            return None
        return BestForK(self.key, self.ties, tuple(self.omega_states), self.omega_paths)


def _float_omegas(k, theta, S, C, sp2, boundary, d_min, d_max, q, span, scale):
    """(Ω′ in floating point, Θ) of the final states (S, C) whose smallest Sp2
    is sp2: the formulas of `omega_terms`, for all of them at once. Only used
    to skip states far below the best, so its last digits do not matter."""
    sum_cut = S * q
    Theta = boundary + C
    omega1 = np.where(Theta >= 1,
                      np.clip(1.0 - np.abs(Theta - theta) / np.maximum(Theta, 1), 0.0, 1.0),
                      1.0)
    if k >= 3 and d_max != d_min:
        omega2 = np.clip((sum_cut - d_min) / (d_max - d_min), 0.0, 1.0)
    else:
        omega2 = 1.0
    sum_w = span - sum_cut
    # An exact integer: k·Σw² stays below _UNREACHED, (Σw)² below span².
    numerator = k * sp2 - sum_w * sum_w
    sigma = np.sqrt(numerator / (k * (k - 1))) / scale
    return omega1 * omega2 / (1.0 + sigma), Theta


def best_for_ks(problem, ks, num_labels, require_theta_le_Theta, without_rule=False,
                count_omega_paths=False):
    """The best (Ω′, Ω3) over partitions into exactly k groups, with its tie
    summary, for every k in `ks`, as {k: BestForK or None}.

    None when no partition is allowed: k exceeds the number of distinct scores,
    or `require_theta_le_Theta` rules every partition out.

    The tables of each range are filled once, for the largest k; every smaller
    k is read from its layer, whose values do not depend on how many layers
    follow. The ranges a smaller k needs are among those of the largest: the
    widest group of fewer groups is never narrower.

    without_rule      : also return, as a second dict, the best of each k when
                        θ <= Θ is not required
    count_omega_paths : count the partitions with each k's best Ω′ (omega_paths)
    """
    grid = problem.grid
    n, g = problem.n, problem.g
    span, gu, gl, scale = grid.span, grid.gamma_u, grid.gamma_l, grid.scale
    ks = sorted(set(ks))
    ruled = {k: None for k in ks}
    free = {k: None for k in ks}

    if 1 in ks:
        # One group: one partition, no tables.
        Theta = int(gu >= span) + int(gl >= span)
        key = exact_key(1, num_labels, span, span * span, 0, Theta,
                        *gap_extremes(problem.gaps_sorted, 1), scale)
        free[1] = BestForK(key, TieSummary(1, problem.withinss([]), 1, ()), omega_paths=1)
        if not (require_theta_le_Theta and num_labels - 1 > Theta):
            ruled[1] = free[1]

    many = [k for k in ks if 2 <= k <= n]
    if many:
        k_max = many[-1]
        if k_max * span * span >= _UNREACHED:
            raise ValueError("the score range is too wide for this grid resolution")
        q, gq, n_sd = _sd_axis(problem, k_max)
        top = sorted(gq, reverse=True)
        reach_sd = [0, 0] + [sum(top[:m - 1]) for m in range(2, k_max + 1)]
        # The widest group cannot be narrower than this, for k_max groups or fewer.
        widest_lower_bound = math.ceil((span - n_sd * q) / k_max)
        extremes = {k: gap_extremes(problem.gaps_sorted, k) for k in many}

        # One tracker per k for the rule's partitions, and one for every
        # partition when the best without the rule is asked for too.
        trackers = {k: [(_Best(count_omega_paths), require_theta_le_Theta)]
                    + ([(_Best(), False)] if without_rule else []) for k in many}

        thresholds = sorted(set(g) | {gu, gl})
        for low, high in zip([-1] + thresholds, thresholds + [None]):
            if (high is not None and high < widest_lower_bound) or low >= span:
                continue
            rng, boundary = _filled_range(problem, k_max, gq, n_sd, reach_sd, low, high)
            memo = {}
            for k in many:
                theta = num_labels - k
                d_min, d_max = extremes[k]
                final = rng.layers[k][n][:, :, 1]
                S, C = np.nonzero(final < _UNREACHED)
                sp2 = final[S, C]
                values, Theta = _float_omegas(k, theta, S, C, sp2, boundary,
                                              d_min, d_max, q, span, scale)
                passes = theta <= Theta
                keys = {}
                for best, rule in trackers[k]:
                    wanted = values >= best.floor()
                    if rule:
                        wanted &= passes
                    for i in np.flatnonzero(wanted):
                        # The floor rises as better states turn up.
                        if values[i] < best.floor():
                            continue
                        s = int(S[i])
                        if i not in keys:
                            keys[i] = exact_key(k, num_labels, span - s * q, int(sp2[i]),
                                                s * q, int(Theta[i]), d_min, d_max, scale)
                        best.offer(keys[i], low, high, s, int(C[i]))
                    best.close_range(problem, rng, k, memo)
        for k in many:
            ruled[k] = trackers[k][0][0].result()
            if without_rule:
                free[k] = trackers[k][1][0].result()

    return (ruled, free) if without_rule else ruled


def best_for_k(problem, k, num_labels, require_theta_le_Theta):
    """The best (Ω′, Ω3) over partitions into exactly k groups, with its tie summary.

    None when no partition is allowed: k exceeds the number of distinct scores,
    or `require_theta_le_Theta` rules every partition out.
    """
    return best_for_ks(problem, [k], num_labels, require_theta_le_Theta)[k]


def _sd_axis(problem, k):
    """Common divisor of the gaps, the gaps in its units, and the largest Sd."""
    q = reduce(math.gcd, problem.g)                 # compress the Sd axis
    gq = [x // q for x in problem.g]
    n_sd = sum(sorted(gq, reverse=True)[:k - 1])    # largest possible Sd, in units of q
    return q, gq, n_sd


def _filled_range(problem, k, gq, n_sd, reach_sd, low, high):
    """The range (low, high] of the widest width with its tables filled, and the
    number of boundary gaps that qualify in it."""
    grid, g = problem.grid, problem.g
    if high is None:                                # W above every gap: nothing qualifies
        big, boundary, max_width = [0] * len(g), 0, grid.span
    else:
        big = [int(x >= high) for x in g]
        boundary = int(grid.gamma_u >= high) + int(grid.gamma_l >= high)
        max_width = high
    n_c = min(k - 1, sum(big))
    rng = _Range(low=low, max_width=max_width, gq=gq, big=big, layers=[])
    _fill_layers(problem.u, k, n_sd, n_c, reach_sd, rng)
    return rng, boundary


def _iter_paths(problem, rng, k, s, c):
    """Cuts of the partitions that end in the final state (s, c) with the smallest
    Sp2, one at a time.

    The same paths `_summarise_tied` counts. In a state (ρ, D, c) Ω1 and Ω2 are
    fixed, so a partition with a larger Sp2 there has a strictly lower Ω′
    (unless Ω′ = 0): these paths are every partition of the state that reaches
    its best Ω′.
    """
    starts = problem.starts

    def walk(m, b, s, c, f, suffix):
        if m == 1:
            yield suffix
            return
        for a, ps, pc, pf in _predecessors(problem, rng, m, b, s, c, f):
            yield from walk(m - 1, a, ps, pc, pf, (starts[a],) + suffix)

    yield from walk(k, problem.n, s, c, 1, ())


def _omega_ranges(problem, k, omega_states):
    """(filled range, s, c) for each state, filling each range once."""
    _, gq, n_sd = _sd_axis(problem, k)
    top = sorted(gq, reverse=True)
    reach_sd = [0, 0] + [sum(top[:m - 1]) for m in range(2, k + 1)]
    filled = {}
    for low, high, s, c in omega_states:
        if (low, high) not in filled:
            filled[(low, high)] = _filled_range(problem, k, gq, n_sd, reach_sd, low, high)[0]
        yield filled[(low, high)], s, c


def iter_partitions(problem, k, omega_states):
    """Cuts of every partition into k groups that ends in one of `omega_states`,
    lazily. Only the ranges named there are filled again, not the whole search."""
    if k == 1:
        yield ()
        return
    for rng, s, c in _omega_ranges(problem, k, omega_states):
        yield from _iter_paths(problem, rng, k, s, c)


def optimal_partition(scores, k, num_labels, U, L, require_theta_le_Theta=False,
                      decimals=None):
    """The partition into exactly k groups with the highest Ω′.

    Comparable to Ckmeans.1d.dp, which also takes k. Equal scores always stay
    in one group. Ties go to the higher Ω3, then the lower withinss, then the
    lower cut positions.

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
