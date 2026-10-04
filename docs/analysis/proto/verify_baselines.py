"""Checks of baselines_proto.py and the numbers the main-code version must reproduce.
Run from the repository root:  python docs/analysis/proto/verify_baselines.py

On Windows run with  python -X utf8 ...  : the output contains characters outside the console code page.
"""
import _paths, random, statistics, sys
from fractions import Fraction
from itertools import combinations

import omega_ckmeans as K
from omega_ckmeans._grid import build_grid
from omega_ckmeans._search import Problem
import baselines_proto as B
from pilot_experiment_design import datasets


def all_cut_sets(xs, k, keep_equal_together):
    ok = [c for c in range(1, len(xs)) if not keep_equal_together or xs[c - 1] != xs[c]]
    return combinations(ok, k - 1)


def groups(xs, cuts):
    b = [0, *cuts, len(xs)]
    return [xs[a:e] for a, e in zip(b[:-1], b[1:])]


def withinss(xs, cuts):
    return sum((sum(x * x for x in g) - Fraction(sum(g) ** 2, len(g)) for g in groups(xs, cuts)), Fraction(0))


def abs_dev(xs, cuts):
    return sum(sum(abs(x - g[(len(g) - 1) // 2]) for x in g) for g in groups(xs, cuts))


def brute(xs, k, cost, keep_equal_together=True):
    best = None
    for cuts in all_cut_sets(xs, k, keep_equal_together):
        key = (cost(xs, cuts), tuple(-c for c in cuts))
        if best is None or key < best[0]:
            best = (key, cuts)
    return best


def brute_wgf(xs, k):
    u = sorted(set(xs), reverse=True); gaps = sorted((a - b for a, b in zip(u[:-1], u[1:])), reverse=True)
    target = sorted(gaps[:k - 1]); best = None
    for cuts in all_cut_sets(xs, k, True):
        if sorted(xs[c - 1] - xs[c] for c in cuts) != target:
            continue
        w = [g[0] - g[-1] for g in groups(xs, cuts)]
        key = (sum(x * x for x in w), tuple(-c for c in cuts))
        if best is None or key < best[0]:
            best = (key, cuts)
    return best[1]


if __name__ == "__main__":
    rng = random.Random(5); cases = bad = split_gain = 0
    for _ in range(600):
        n = rng.randint(2, 11); kind = rng.choice(["int", "narrow", "even", "dups"])
        if kind == "int": v = [rng.randint(10, 99) for _ in range(n)]
        elif kind == "narrow": v = [50 + rng.randint(0, 6) for _ in range(n)]
        elif kind == "even": v = [20 + 5 * i for i in range(n)]
        else:
            pool = [rng.randint(20, 95) for _ in range(rng.randint(2, 5))]; v = [rng.choice(pool) for _ in range(n)]
        grid = build_grid(v, 100, 0); p = Problem(grid); xs = list(grid.xs)
        for k in range(1, min(p.n, 6) + 1):
            cases += 1
            if B.kmeans_cuts(p, k) != brute(xs, k, withinss)[1]: bad += 1
            if B.kmedoids_cuts(p, k) != brute(xs, k, abs_dev)[1]: bad += 1
            if B.widest_gap_cuts(p, k) != brute_wgf(xs, k): bad += 1
            # does forbidding cuts between equal scores ever cost anything for k-means / k-medoids?
            if k <= len(xs):
                if brute(xs, k, withinss, False)[0][0] < brute(xs, k, withinss)[0][0]: split_gain += 1
                if brute(xs, k, abs_dev, False)[0][0] < brute(xs, k, abs_dev)[0][0]: split_gain += 1
    print(f"partitioners against trying every partition: {cases} (dataset, k) cases, 3 partitioners each, mismatches {bad}")
    print(f"cases where separating equal scores would lower the k-means or k-medoids cost: {split_gain}")

    D = datasets()
    print("\nsame N as printed: re-written partition identical to the printed one?")
    same = total = 0
    for name in ("EMP1", "EMP2", "STD1", "STD2"):
        d = D[name]; p = Problem(build_grid(d["scores"], d["U"], d["L"]))
        for m, cuts in d["methods"].items():
            if m not in B.PARTITIONERS:
                continue
            own = B.PARTITIONERS[m](p, len(cuts) + 1); total += 1; same += own == tuple(cuts)
            print(f"  {name:5} {m:8} N={len(cuts) + 1}: {'identical' if own == tuple(cuts) else 'DIFFERENT'}  re-written {own}")
    print(f"  identical: {same} of {total}")

    print("\nthe loop run to its end: N and Ω′ of each method, M-CPD, and ours")
    for name, d in D.items():
        v, nl, U, L = d["scores"], len(d["labels"]), d["U"], d["L"]
        winner, best, res = B.m_cpd(v, nl, U, L); ours = K.grade(v, d["labels"], U, L)
        tried = {m: [e.N for e in B.cpd_loop(v, nl, U, L, f)[1]] for m, f in B.PARTITIONERS.items()}
        print(f"  {name:8} " + " | ".join(f"{m} N={e.N} {e.omega_prime:.4f} tried {tried[m]}" for m, e in res.items())
              + f" | M-CPD = {winner} {best.omega_prime:.4f} | ours N={ours.N} {ours.evaluation.omega_prime:.4f}")

    # many equal gaps: the tie rule must not enumerate combinations
    import time
    v = list(range(0, 101)); p = Problem(build_grid(v, 100, 0)); t = time.time(); c = B.widest_gap_cuts(p, 8)
    print(f"\n101 evenly spaced scores, 8 groups by widest gaps: cuts {c} in {time.time() - t:.2f}s")
