"""Comparison methods: the CPD paper's WGF-CPD, K-CPD, PAM-CPD and M-CPD, re-written.

These are stand-ins for the methods of the CPD paper (PeerJ CS 2804), not the
paper's tool. They use the same integer grid and the same Ω′ as the main
method, and nothing in them is random (docs/analysis/12 section 4):

    WGF-CPD  cut at the widest gaps; when more gaps are as wide as the
             narrowest chosen one than are needed, the choice with the most
             uniform group widths (the paper's stated rule: smallest σ)
    K-CPD    exact 1-D k-means: lowest withinss, the objective of Ckmeans.1d.dp
    PAM-CPD  exact 1-D k-medoids: lowest sum of distances to the group median
    M-CPD    the one of the three with the highest Ω′

Each runs inside the paper's loop (Algorithms 1-3): round j = 0 uses |L|
groups, then while j <= Θ round j uses |L| - j groups, Θ being that of the
latest round; the round with the highest Ω′ is returned.

Equal scores always stay in one group. When costs are equal the lower cut
positions win, as in the main method. Ω′ is compared exactly, as in the main
method (docs/analysis/18).

This module is deliberately not exported from `omega_ckmeans`: import it as
`omega_ckmeans.baselines`.
"""

from __future__ import annotations

from ._evaluate import compare_omega, evaluate_on_grid
from ._grid import build_grid, check_num_labels
from ._search import Problem

METHODS = ("WGF-CPD", "K-CPD", "PAM-CPD")


def _lowest_cost_cuts(problem, k, group_cost):
    """Cuts of the partition of the distinct scores into k groups with the lowest
    total cost. `group_cost(a, b)` is the exact cost of distinct scores a..b-1.

    Among partitions of equal cost the lower cut positions win: cuts are compared
    from the top grade down, and a lower position is a larger index.
    """
    n, starts = problem.n, problem.starts
    # best[b] = (cost, cuts) for the first b distinct scores in the current number of groups
    best = {b: (group_cost(0, b), ()) for b in range(1, n + 1)}
    for m in range(2, k + 1):
        cur = {}
        for b in range(m, n + 1):
            chosen = None
            for a in range(m - 1, b):               # the last group is distinct scores a..b-1
                cost, cuts = best[a]
                cost = cost + group_cost(a, b)
                cuts = cuts + (starts[a],)
                if chosen is None or cost < chosen[0] or (cost == chosen[0] and cuts > chosen[1]):
                    chosen = (cost, cuts)
            cur[b] = chosen
        best = cur
    return best[n][1]


def _kmeans_cuts(problem, k):
    return _lowest_cost_cuts(problem, k, problem.group_withinss)


def _kmedoids_cuts(problem, k):
    xs, starts = problem.grid.xs, problem.starts
    prefix = [0]
    for x in xs:
        prefix.append(prefix[-1] + x)

    def cost(a, b):
        """Sum of |x - median| over every copy of distinct scores a..b-1 (an integer)."""
        i, j = starts[a], starts[b]
        mid = (i + j - 1) // 2
        median = xs[mid]
        above = (prefix[mid + 1] - prefix[i]) - median * (mid + 1 - i)
        below = median * (j - 1 - mid) - (prefix[j] - prefix[mid + 1])
        return above + below

    return _lowest_cost_cuts(problem, k, cost)


def _widest_gap_cuts(problem, k):
    """Cuts at the k-1 widest gaps.

    Gaps wider than the narrowest chosen one are always cut. Gaps exactly as wide
    are interchangeable; among them the choice with the smallest sum of squared
    group widths is taken (the cut gaps sum to the same value either way, so this
    is the smallest σ). The choices are never enumerated: a dynamic programme
    walks the candidate cuts from the top.
    """
    n, u, starts, g = problem.n, problem.u, problem.starts, problem.g
    if k == 1:
        return ()
    threshold = sorted(g, reverse=True)[k - 2]
    # A candidate b is the cut after the first b distinct scores.
    candidates = [b for b in range(1, n) if g[b - 1] >= threshold]
    must_cut = [g[b - 1] > threshold for b in candidates]
    optional_needed = (k - 1) - sum(must_cut)
    points = [0, *candidates, n]                    # possible group boundaries
    last = len(points) - 1

    # state[(i, t)] = (sum of squared widths, cuts): a group ends at points[i]
    # and t optional cuts have been used so far.
    state = {(0, 0): (0, ())}
    for i in range(1, last + 1):
        for j in range(i - 1, -1, -1):              # the group is points[j]..points[i]
            width = u[points[j]] - u[points[i] - 1]
            for t in range(optional_needed + 1):
                if (j, t) not in state:
                    continue
                used = t if i == last or must_cut[i - 1] else t + 1
                if used > optional_needed:
                    continue
                cost, cuts = state[(j, t)]
                cost += width * width
                if i != last:
                    cuts = cuts + (starts[points[i]],)
                old = state.get((i, used))
                if old is None or cost < old[0] or (cost == old[0] and cuts > old[1]):
                    state[(i, used)] = (cost, cuts)
            if j >= 1 and must_cut[j - 1]:          # a group cannot run across a cut that must be made
                break
    return state[(last, optional_needed)][1]


_PARTITIONERS = {"WGF-CPD": _widest_gap_cuts, "K-CPD": _kmeans_cuts, "PAM-CPD": _kmedoids_cuts}


def _partitioner(method):
    try:
        return _PARTITIONERS[method]
    except KeyError:
        raise ValueError(f"method must be one of {', '.join(METHODS)}") from None


def _cuts_on_grid(problem, k, method):
    if k > problem.n:
        return None
    return _partitioner(method)(problem, k)


def partition_cuts(scores, k, U, L, method, decimals=None):
    """Cuts of the method's partition into k groups (the convention of the main
    method's `cuts`), or None when k exceeds the number of distinct scores."""
    if isinstance(k, bool) or int(k) != k or k < 1:
        raise ValueError("k must be a positive integer")
    grid = build_grid(scores, U, L, decimals)
    return _cuts_on_grid(Problem(grid), int(k), method)


def _loop_on_grid(problem, num_labels, method):
    grid = problem.grid

    def evaluate(k):
        return evaluate_on_grid(grid, _cuts_on_grid(problem, k, method), num_labels)

    # Round j = 0: |L| groups, or as many as there are distinct scores.
    tried = [evaluate(min(num_labels, problem.n))]
    Theta = tried[0].Theta
    j = 1
    while j <= Theta and num_labels - j >= 1:
        k = num_labels - j
        if k <= problem.n:
            tried.append(evaluate(k))
            Theta = tried[-1].Theta
        j += 1

    chosen = tried[0]                               # the earliest round wins a tie
    for result in tried[1:]:
        if compare_omega(result.exact_a, result.exact_v,
                         chosen.exact_a, chosen.exact_v) > 0:
            chosen = result
    return chosen, tried


def cpd_loop(scores, num_labels, U, L, method, decimals=None):
    """The paper's loop with one method.

    Returns (the result the loop chooses, the results of every round tried);
    each result is a PartitionEvaluation.
    """
    num_labels = check_num_labels(num_labels)
    _partitioner(method)
    grid = build_grid(scores, U, L, decimals)
    return _loop_on_grid(Problem(grid), num_labels, method)


def m_cpd(scores, num_labels, U, L, decimals=None):
    """M-CPD: the method whose loop result has the highest Ω′; ties go to the
    first in the order WGF-CPD, K-CPD, PAM-CPD.

    Returns (name of the chosen method, its result, {method: result}).
    """
    num_labels = check_num_labels(num_labels)
    problem = Problem(build_grid(scores, U, L, decimals))
    results = {method: _loop_on_grid(problem, num_labels, method)[0] for method in METHODS}
    chosen = METHODS[0]
    for method in METHODS[1:]:
        a, b = results[method], results[chosen]
        if compare_omega(a.exact_a, a.exact_v, b.exact_a, b.exact_v) > 0:
            chosen = method
    return chosen, results[chosen], results
