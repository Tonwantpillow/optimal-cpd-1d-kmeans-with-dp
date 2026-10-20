"""Theorem 3 where the tie spans several numbers of groups (the case Lemma 7 is needed for).

Every instance of a small family is graded by the package and by the exact reference of ref.py
(no rounding). Reported: how many instances have a tied set containing partitions with different N,
how many of those are decided by withinss / by cut position, and mismatches.

  python t_cross_n.py
"""
import os
import random
import sys
from itertools import product

sys.path.insert(0, os.environ["REVIEW_REPO"])
from omega_ckmeans import grade                         # noqa: E402

from ref import best_exact, cmp_kappa, describe, omega1  # noqa: E402
from t_lemmas import build                               # noqa: E402

n_inst = n_grade = cross = cross_withinss = cross_cut = cannot = 0
bad = []
rng = random.Random(9)
for nd in range(1, 6):
    for gaps in product([1, 2, 3], repeat=nd - 1):
        for gu, gl in product([0, 1, 2, 5, 20], repeat=2):
            for mult in ([1] * nd, [rng.choice([1, 2, 3]) for _ in range(nd)]):
                inst = build(gaps, gu, gl, mult)
                n_inst += 1
                desc = [describe(inst, p) for N in range(1, nd + 1) for p in inst.prefixes(N)]
                for nl in range(1, 2 * nd + 3):
                    r = grade(inst.xs, list(range(nl)), inst.U, inst.L)
                    n_grade += 1
                    recs = [(omega1(x["Theta"], nl - x["N"]) * x["o2"], x["var"], x["wss"], x["cuts"])
                            for x in desc if x["N"] <= nl and nl - x["N"] <= x["Theta"]]
                    want = best_exact(recs)
                    if want is None:
                        cannot += 1
                        if r.status != "cannot_grade":
                            bad.append((inst.xs, inst.U, inst.L, nl, "expected cannot_grade"))
                        continue
                    win, n_tied, n_low = want
                    decided = "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position")
                    tied = [x for x in recs if cmp_kappa((x[0], x[1]), (win[0], win[1])) == 0]
                    if len({len(x[3]) for x in tied}) > 1:
                        cross += 1
                        cross_withinss += decided == "withinss"
                        lowest = [x for x in tied if x[2] == win[2]]
                        cross_cut += len({len(x[3]) for x in lowest}) > 1
                    if r.status != "ok" or (r.cuts, r.n_tied, r.decided_by) != (win[3], n_tied, decided):
                        bad.append((inst.xs, inst.U, inst.L, nl, r.status, r.cuts, r.n_tied, r.decided_by,
                                    win[3], n_tied, decided))
print(f"instances {n_inst:,}; grade calls {n_grade:,}; cannot_grade {cannot:,}")
print(f"tied set spans several N: {cross:,} (decided by withinss: {cross_withinss:,}; "
      f"lowest-withinss set itself spans several N, so rule (4) compares cut lists of different length: {cross_cut:,})")
print(f"mismatches between the package and the exact rule: {len(bad)}")
for b in bad[:10]:
    print("  ", b)
