"""Theorems 2-3 on larger instances (12-17 distinct scores at most), where the exact reference
of ref.py is too slow. Reference: tests/exhaustive.py of the repository (float Omega', rounded to
12 decimals, every partition listed).

  python t_theorems_big.py <n_instances> [seed]
"""
import os
import random
import sys

sys.path.insert(0, os.environ["REVIEW_REPO"])
sys.path.insert(0, os.path.join(os.environ["REVIEW_REPO"], "tests"))
import exhaustive as EX                                 # noqa: E402
from omega_ckmeans import grade, optimal_partition       # noqa: E402


def make(rng):
    shape = rng.choice(["equal gaps", "one huge gap", "class-like", "half points", "two decimals",
                        "tie rich", "at U and L"])
    n = rng.randint(12, 17)
    if shape == "equal gaps":
        step = rng.choice([1, 2, 3, 5])
        v = [10 + step * i for i in range(n)]
    elif shape == "one huge gap":
        v = [rng.randint(0, 25) for _ in range(n)]
        for i in range(rng.randint(1, n // 2)):
            v[i] += 60
    elif shape == "class-like":
        v = [min(100, max(0, round(rng.gauss(62, 14)))) for _ in range(n)]
    elif shape == "half points":
        v = [rng.randint(60, 190) / 2 for _ in range(n)]
    elif shape == "two decimals":
        v = [rng.randint(0, 500) / 100 for _ in range(n)]
    elif shape == "tie rich":
        v = [5 * rng.randint(4, 16) for _ in range(n)]
    else:
        v = [rng.randint(0, 100) for _ in range(n)]
        v[0], v[1] = 100, 0
    top = 5 if shape == "two decimals" else 100
    U = rng.choice([top, top, max(v)])
    L = rng.choice([0, 0, min(v)])
    return shape, v, U, L, rng.randint(2, 9)


if __name__ == "__main__":
    n_inst = int(sys.argv[1])
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    bad, shapes = [], {}
    n_opt = n_grade = ties = listed = 0
    for _ in range(n_inst):
        shape, v, U, L, nl = make(rng)
        shapes[shape] = shapes.get(shape, 0) + 1
        nd = len(set(v))
        for k in range(1, min(nl, nd) + 1):
            for restricted in (False, True):
                got = optimal_partition(v, k, nl, U, L, restricted)
                want = EX.best_for_k(v, k, nl, U, L, restricted)
                n_opt += 1
                if (got is None) != (want is None):
                    bad.append(("None mismatch", shape, sorted(v, reverse=True), U, L, nl, k, restricted))
                elif got is not None:
                    ties += want["n_tied"] > 1
                    if (got.cuts, got.n_tied, got.decided_by) != (want["cuts"], want["n_tied"], want["decided_by"]):
                        bad.append(("optimal_partition", shape, sorted(v, reverse=True), U, L, nl, k, restricted,
                                    (got.cuts, got.n_tied, got.decided_by), want))
        r = grade(v, [f"G{i}" for i in range(nl)], U, L)
        want = EX.best_overall(v, nl, U, L)
        n_grade += 1
        if r.status == "cannot_grade":
            if want is not None or nl <= 2 * nd + 1:
                bad.append(("cannot_grade", shape, sorted(v, reverse=True), U, L, nl))
        elif want is None or (r.cuts, r.n_tied, r.decided_by) != (want["cuts"], want["n_tied"], want["decided_by"]):
            bad.append(("grade", shape, sorted(v, reverse=True), U, L, nl, (r.cuts, r.n_tied, r.decided_by), want))
    print(f"instances {n_inst}, shapes {shapes}")
    print(f"optimal_partition comparisons {n_opt} (with ties: {ties}), grade comparisons {n_grade}, mismatches {len(bad)}")
    for b in bad[:10]:
        print("  ", b)
