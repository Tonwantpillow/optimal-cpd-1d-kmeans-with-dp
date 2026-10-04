"""Probe of the one place where the search and the written tie rule could part (docs/analysis/13 section 6):
Ω′ and Ω3 are compared after rounding to 12 decimals; the search keeps, for each state, only the partitions
with the smallest Sp2. Two partitions of one state whose Ω3 differ by less than 1e-12 would be tied under the
written rule, but the search would see only one of them.

Run from the repository root:  python -X utf8 docs/analysis/proto/probe_rounding_ties.py <decimals> <cases> [seed]
Every case is checked against trying every partition (same evaluator, exact withinss)."""
import _paths, random, sys
from itertools import combinations

import omega_ckmeans as K
from omega_ckmeans._evaluate import COMPARE_DECIMALS, evaluate_on_grid
from omega_ckmeans._grid import build_grid
from omega_ckmeans._search import Problem


def brute(v, k, num_labels, U, L, decimals):
    grid = build_grid(v, U, L, decimals); p = Problem(grid)
    best = None; tied = 0; merged = 0; seen = {}
    for prefix in combinations(range(1, p.n), k - 1):
        cuts = tuple(p.starts[b] for b in prefix)
        e = evaluate_on_grid(grid, cuts, num_labels)
        top = (round(e.omega_prime, COMPARE_DECIMALS), round(e.omega3, COMPARE_DECIMALS))
        key = (top, -p.withinss(prefix), cuts)
        widths = [round(w * grid.scale) for w in e.widths]
        seen.setdefault(top, set()).add((sum(round(g * grid.scale) for g in e.gaps), sum(w * w for w in widths), e.Theta))
        if best is None or top > best[0][0]:
            best, tied = (key, cuts), 1
        elif top == best[0][0]:
            tied += 1
            if key > best[0]:
                best = (key, cuts)
    # states of the best key that share (Sd, Θ) but differ in Sp2: the rounding merged two different Ω3
    states = seen[best[0][0]]
    merged = len(states) - len({(sd, th) for sd, _, th in states})
    return best[1], tied, merged


def case(rng, decimals):
    n = rng.randint(5, 11); k = rng.randint(3, min(6, n)); unit = 10 ** -decimals
    kind = rng.choice(["even", "even+far", "random", "two blocks"])
    if kind == "random":
        v = [round(rng.uniform(0, 100), decimals) for _ in range(n)]
    else:
        step = rng.choice([1, 2, 5, 7.5]); start = rng.uniform(5, 30)
        v = [round(start + step * i + unit * rng.randint(-3, 3), decimals) for i in range(n)]
        if kind == "even+far":
            v[-1] = round(rng.uniform(80, 100), decimals); v[0] = round(rng.uniform(0, 3), decimals)
        if kind == "two blocks":
            v = [x if i < n // 2 else round(x + 40, decimals) for i, x in enumerate(v)]
    v = [min(100.0, max(0.0, x)) for x in v]
    return v, k, k + rng.randint(0, 2)


if __name__ == "__main__":
    decimals, cases = int(sys.argv[1]), int(sys.argv[2]); rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 11)
    done = wrong = merged_cases = 0; first = None
    for _ in range(cases):
        v, k, nl = case(rng, decimals)
        if len(set(v)) < k:
            continue
        cuts, tied, merged = brute(v, k, nl, 100, 0, decimals)
        r = K.optimal_partition(v, k, nl, 100, 0, decimals=decimals)
        done += 1; merged_cases += merged > 0
        if r.cuts != cuts or r.n_tied != tied:
            wrong += 1
            first = first or (sorted(v, reverse=True), k, nl, cuts, tied, r.cuts, r.n_tied)
    print(f"decimals {decimals}: {done} cases, package differs from trying everything in {wrong}; "
          f"cases where rounding merged two different Sp2 at the best key: {merged_cases}")
    if first:
        print("  first difference: scores", first[0], "k", first[1], "|L|", first[2])
        print("    trying everything: cuts", first[3], "tied", first[4], "| package: cuts", first[5], "tied", first[6])
