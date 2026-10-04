"""PROTOTYPE of the comparison methods: the CPD paper's WGF-CPD, K-CPD, PAM-CPD and M-CPD re-written
without randomness, on the integer grid of `omega_ckmeans`. A reference for the main code, not the main code.

They are stand-ins, not the paper's tool:
  WGF-CPD  cut at the widest gaps; among equally wide candidates the set with the most uniform group widths
           (the paper's stated tie rule: smallest σ)
  K-CPD    exact 1-D k-means (lowest withinss, the objective of Ckmeans.1d.dp)
  PAM-CPD  exact 1-D k-medoids (lowest sum of absolute deviations from the group median)
  M-CPD    the one of the three with the highest Ω′
Each runs inside the paper's loop (Algorithms 1-3): j = 0 with |L| groups, then while j <= Θ use |L| - j
groups; the j with the highest Ω′ is returned (the earliest j when equal).

Equal scores are never separated: the partitioners work on distinct scores with their counts.
Remaining ties are broken the same way everywhere: the lower cut positions win (at the first cut that
differs, from the top grade down, the cut at the lower score).
"""
from fractions import Fraction

from omega_ckmeans._evaluate import evaluate_on_grid
from omega_ckmeans._grid import build_grid
from omega_ckmeans._search import Problem


def _best_partition(problem, k, group_cost):
    """Partition of the distinct scores into k groups with the lowest total cost; ties: lower cut positions."""
    n, starts = problem.n, problem.starts
    if k > n:
        return None
    best = {b: (group_cost(0, b), ()) for b in range(1, n + 1)}
    for m in range(2, k + 1):
        cur = {}
        for b in range(m, n + 1):
            choice = None
            for a in range(m - 1, b):
                cost, cuts = best[a]
                cand = (cost + group_cost(a, b), cuts + (starts[a],))
                if choice is None or cand[0] < choice[0] or (cand[0] == choice[0] and cand[1] > choice[1]):
                    choice = cand
            cur[b] = choice
        best = cur
    return best[n][1]


def kmeans_cuts(problem, k):
    return _best_partition(problem, k, problem.group_withinss)


def kmedoids_cuts(problem, k):
    xs, starts = problem.grid.xs, problem.starts
    prefix = [0]
    for x in xs:
        prefix.append(prefix[-1] + x)

    def cost(a, b):                                   # all copies of distinct scores a..b-1
        i, j = starts[a], starts[b]; mid = (i + j - 1) // 2; med = xs[mid]
        return (prefix[mid + 1] - prefix[i]) - med * (mid + 1 - i) + med * (j - 1 - mid) - (prefix[j] - prefix[mid + 1])
    return _best_partition(problem, k, cost)


def widest_gap_cuts(problem, k):
    """Cuts at the k-1 widest gaps. Gaps as wide as the narrowest chosen one are interchangeable: among them
    the choice with the smallest sum of squared group widths (= smallest σ, the cut gaps being equal in sum)."""
    n, u, starts, g = problem.n, problem.u, problem.starts, problem.g
    if k > n:
        return None
    if k == 1:
        return ()
    threshold = sorted(g, reverse=True)[k - 2]
    sure = [b for b in range(1, n) if g[b - 1] > threshold]          # b = number of distinct scores above the cut
    tied = [b for b in range(1, n) if g[b - 1] == threshold]
    need = k - 1 - len(sure)
    cand = sorted(sure + tied); is_sure = [b in set(sure) for b in cand]
    points = [0] + cand + [n]                                          # group boundaries in distinct-score counts
    width = lambda a, b: u[a] - u[b - 1]
    # state[(i, t)] = (sum of squared widths, cuts) with the last boundary at points[i] and t tied cuts used
    state = {(0, 0): (0, ())}
    for i in range(1, len(points)):
        last = i == len(points) - 1
        for j in range(i - 1, -1, -1):
            for t in range(need + 1):
                if (j, t) not in state:
                    continue
                t2 = t if last or is_sure[i - 1] else t + 1
                if t2 > need:
                    continue
                cost, cuts = state[(j, t)]
                new = (cost + width(points[j], points[i]) ** 2, cuts if last else cuts + (starts[points[i]],))
                old = state.get((i, t2))
                if old is None or new[0] < old[0] or (new[0] == old[0] and new[1] > old[1]):
                    state[(i, t2)] = new
            if j >= 1 and is_sure[j - 1]:                              # a sure cut cannot be skipped
                break
    return state[(len(points) - 1, need)][1]


PARTITIONERS = {"WGF-CPD": widest_gap_cuts, "K-CPD": kmeans_cuts, "PAM-CPD": kmedoids_cuts}


def cpd_loop(scores, num_labels, U, L, partitioner, decimals=None):
    """The paper's loop with one partitioner. Returns (chosen evaluation, [evaluation for each j tried])."""
    grid = build_grid(scores, U, L, decimals); problem = Problem(grid)
    tried = []
    k = min(num_labels, problem.n)
    e = evaluate_on_grid(grid, partitioner(problem, k), num_labels); tried.append(e); Theta = e.Theta; j = 1
    while j <= Theta and num_labels - j >= 1:
        k = num_labels - j
        if k <= problem.n:
            e = evaluate_on_grid(grid, partitioner(problem, k), num_labels); tried.append(e); Theta = e.Theta
        j += 1
    best = tried[0]
    for e in tried[1:]:
        if round(e.omega_prime, 12) > round(best.omega_prime, 12):
            best = e
    return best, tried


def m_cpd(scores, num_labels, U, L, decimals=None):
    """Returns (name of the winning method, its evaluation, {method: evaluation}); ties: WGF, K, PAM order."""
    results = {name: cpd_loop(scores, num_labels, U, L, f, decimals)[0] for name, f in PARTITIONERS.items()}
    winner = max(results, key=lambda name: (round(results[name].omega_prime, 12), -list(PARTITIONERS).index(name)))
    return winner, results[winner], results
