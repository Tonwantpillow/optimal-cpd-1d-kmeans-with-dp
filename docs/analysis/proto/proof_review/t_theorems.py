"""Theorems 1-3 of docs/analysis/13: the package against two references.

  reference A  ref.py: exact arithmetic, the order (1)-(4) of the proof with NO rounding
  reference B  tests/exhaustive.py of the repository: float Omega', rounded to 12 decimals
               (only used when the scores have at most two decimals)

For every instance, every k = 1..min(n', |L|) and both A = all partitions / A = theta <= Theta:
`optimal_partition` must return the same cuts, n_tied and decided_by; `grade` must return the
same cuts, N, n_tied, decided_by, or "cannot_grade" exactly when |L| > 2n'+1.

  python t_theorems.py <n_instances> [seed]
"""
import os
import random
import sys
from fractions import Fraction as F

sys.path.insert(0, os.environ["REVIEW_REPO"])
sys.path.insert(0, os.path.join(os.environ["REVIEW_REPO"], "tests"))
import exhaustive as EX                                 # noqa: E402
from omega_ckmeans import grade, optimal_partition       # noqa: E402

from ref import Inst, best_exact, describe, omega1       # noqa: E402

SHAPES = ["equal gaps", "one huge gap", "at U and L", "few distinct", "narrow", "random int",
          "half points", "one decimal", "two decimals", "three decimals", "tie rich", "two blocks"]


def make(rng):
    shape = rng.choice(SHAPES)
    d = 0
    n = rng.randint(2, 11)
    if shape == "equal gaps":
        step, start = rng.choice([1, 2, 5, 7]), rng.randint(0, 30)
        v = [start + step * i for i in range(n)]
        if rng.random() < 0.4:
            v += [rng.choice(v) for _ in range(rng.randint(1, 3))]
    elif shape == "one huge gap":
        base = rng.randint(0, 20)
        v = [base + rng.randint(0, 8) for _ in range(n)]
        for i in range(rng.randint(1, max(1, n // 2))):
            v[i] += rng.randint(40, 70)
    elif shape == "at U and L":
        v = [rng.randint(0, 100) for _ in range(n)]
        v[0], v[-1] = 100, 0
    elif shape == "few distinct":
        pool = [rng.randint(0, 100) for _ in range(rng.randint(1, 3))]
        v = [rng.choice(pool) for _ in range(n)]
    elif shape == "narrow":
        base = rng.randint(30, 80)
        v = [base + rng.randint(0, 6) for _ in range(n)]
    elif shape == "random int":
        v = [rng.randint(0, 100) for _ in range(n)]
    elif shape == "half points":
        d = 1
        v = [rng.randint(0, 200) * 5 for _ in range(n)]            # grid units of 0.1
    elif shape == "one decimal":
        d = 1
        v = [rng.randint(0, 1000) for _ in range(n)]
    elif shape == "two decimals":
        d = 2
        v = [rng.randint(0, 500) for _ in range(n)]                # 0.00 .. 5.00
    elif shape == "three decimals":
        d = 3
        v = [rng.randint(0, 4000) for _ in range(n)]
    elif shape == "tie rich":
        step = rng.choice([1, 3, 10])
        v = [step * rng.randint(0, 6) for _ in range(n)]
    else:
        v = [rng.randint(0, 6) + (50 if i % 2 else 0) for i in range(n)]
    scale = 10 ** d
    hi, lo = max(v), min(v)
    top = {0: 100, 1: 1000, 2: 500, 3: 4000}[d]
    U = rng.choice([hi, hi, max(top, hi), hi + rng.randint(0, 30 * scale), hi + (hi - lo)])
    L = rng.choice([lo, lo, min(0, lo), lo - rng.randint(0, 30 * scale), lo - (hi - lo)])
    nd = len(set(v))
    labels = {rng.randint(1, 9), rng.randint(1, 2 * nd + 3), nd}
    return shape, v, U, L, d, sorted(labels)


def run(n_inst, seed):
    rng = random.Random(seed)
    stats = dict(instances=0, optimal_partition=0, grade=0, cannot_grade=0, none=0, ties=0,
                 cut_position=0, withinss=0, cross_n_ties=0, refB=0)
    shapes = {}
    bad = []
    for _ in range(n_inst):
        shape, v, U, L, d, label_counts = make(rng)
        scale = 10 ** d
        inst = Inst(v, U, L, scale)
        scores = [x / scale for x in v]
        Uf, Lf = U / scale, L / scale
        stats["instances"] += 1
        shapes[shape] = shapes.get(shape, 0) + 1
        desc = {N: [describe(inst, p) for p in inst.prefixes(N)] for N in range(1, inst.nd + 1)}
        for nl in label_counts:
            pooled = []
            for k in range(1, min(nl, inst.nd) + 1):
                theta = nl - k
                for restricted in (False, True):
                    recs = [(omega1(x["Theta"], theta) * x["o2"], x["var"], x["wss"], x["cuts"])
                            for x in desc[k] if not (restricted and theta > x["Theta"])]
                    if restricted:
                        pooled += recs
                    want = best_exact(recs)
                    got = optimal_partition(scores, k, nl, Uf, Lf, restricted)
                    stats["optimal_partition"] += 1
                    where = (shape, sorted(scores, reverse=True), Uf, Lf, nl, k, restricted)
                    if want is None or got is None:
                        stats["none"] += 1
                        if (want is None) != (got is None):
                            bad.append(("None mismatch", where))
                        continue
                    win, n_tied, n_low = want
                    decided = "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position")
                    stats["ties"] += n_tied > 1
                    if (got.cuts, got.n_tied, got.decided_by) != (win[3], n_tied, decided):
                        bad.append(("optimal_partition vs exact", where,
                                    (got.cuts, got.n_tied, got.decided_by), (win[3], n_tied, decided)))
                    # the value: Omega' = A / (1 + sqrt(var))
                    exact_val = float(win[0]) / (1 + float(win[1]) ** 0.5)
                    if abs(got.evaluation.omega_prime - exact_val) > 1e-12:
                        bad.append(("omega value", where, got.evaluation.omega_prime, exact_val))
                    if d <= 2:
                        b = EX.best_for_k(scores, k, nl, Uf, Lf, restricted)
                        stats["refB"] += 1
                        if (got.cuts, got.n_tied, got.decided_by) != (b["cuts"], b["n_tied"], b["decided_by"]):
                            bad.append(("optimal_partition vs repository brute force", where,
                                        (got.cuts, got.n_tied, got.decided_by), b))
            # ---- the complete rule
            r = grade(scores, [f"G{i}" for i in range(nl)], Uf, Lf)
            stats["grade"] += 1
            where = (shape, sorted(scores, reverse=True), Uf, Lf, nl)
            want = best_exact(pooled)
            if nl > 2 * inst.nd + 1:
                stats["cannot_grade"] += 1
                if r.status != "cannot_grade" or want is not None:
                    bad.append(("cannot_grade expected", where, r.status))
                continue
            if r.status != "ok" or want is None:
                bad.append(("grade status", where, r.status, want is None))
                continue
            win, n_tied, n_low = want
            decided = "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position")
            stats["cut_position"] += decided == "cut_position"
            stats["withinss"] += decided == "withinss"
            if (r.cuts, r.N, r.n_tied, r.decided_by) != (win[3], len(win[3]) + 1, n_tied, decided):
                bad.append(("grade vs exact", where, (r.cuts, r.N, r.n_tied, r.decided_by),
                            (win[3], len(win[3]) + 1, n_tied, decided)))
            # ties that span several N
            tiedN = {len(x[3]) for x in pooled
                     if x[1] == win[1] and x[0] == win[0]}
            stats["cross_n_ties"] += len(tiedN) > 1
            if d <= 2:
                b = EX.best_overall(scores, nl, Uf, Lf)
                if (r.cuts, r.n_tied, r.decided_by) != (b["cuts"], b["n_tied"], b["decided_by"]):
                    bad.append(("grade vs repository brute force", where, (r.cuts, r.n_tied, r.decided_by), b))
    return stats, shapes, bad


if __name__ == "__main__":
    n_inst = int(sys.argv[1])
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    stats, shapes, bad = run(n_inst, seed)
    print(f"seed {seed}: {stats}")
    print(f"shapes: {shapes}")
    print(f"mismatches: {len(bad)}")
    for b in bad[:10]:
        print("  ", b)
