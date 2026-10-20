"""`TieSummary.merge` across different numbers of groups (the step of Theorem 3 that no real input
in the other tests reached, because no tie spanning several N was ever found).

For an instance, take a set T of partitions that contains partitions with different N and EQUAL
withinss (such sets exist; ties on kappa are not needed to test the merge itself). Build one
TieSummary per N by listing, merge them the way `grade` does, and compare with rules (3)-(4)
applied to the whole set by listing, rule (4) being "at the first cut that differs, the cut at the
lower score wins".

  python t_merge.py [n_instances]
"""
import os
import random
import sys

sys.path.insert(0, os.environ["REVIEW_REPO"])
from omega_ckmeans._search import TieSummary             # noqa: E402

from ref import describe                                 # noqa: E402
from t_lemmas import build                               # noqa: E402

rng = random.Random(12)
n_inst = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
sets = bad = multi_n_equal = 0
for _ in range(n_inst):
    nd = rng.randint(3, 9)
    gaps = [rng.choice([1, 1, 2, 3]) for _ in range(nd - 1)]
    mult = [rng.choice([1, 1, 2, 3]) for _ in range(nd)]
    inst = build(gaps, 0, 0, mult)
    parts = [describe(inst, p) for N in range(1, nd + 1) for p in inst.prefixes(N)]
    by_wss = {}
    for d in parts:
        by_wss.setdefault(d["wss"], []).append(d)
    for w, group in by_wss.items():
        if len({d["N"] for d in group}) < 2:
            continue
        multi_n_equal += 1
        others = [d for d in parts if d["wss"] > w]
        T = group + rng.sample(others, min(len(others), rng.randint(0, 6)))
        sets += 1
        merged = None
        for N in sorted({d["N"] for d in T}, reverse=rng.random() < 0.5):
            mine = [d for d in T if d["N"] == N]
            low = min(d["wss"] for d in mine)
            lowest = [d["cuts"] for d in mine if d["wss"] == low]
            merged = TieSummary(len(mine), low, len(lowest), max(lowest)).merge(merged)
        # rules (3)-(4) by listing
        lowest = [d["cuts"] for d in T if d["wss"] == w]
        win = lowest[0]
        for c in lowest[1:]:
            i = next(i for i in range(min(len(c), len(win))) if c[i] != win[i])   # Lemma 7: exists
            if c[i] > win[i]:
                win = c
        if (merged.n_tied, merged.withinss, merged.n_lowest_withinss, merged.cuts) != (len(T), w, len(lowest), win):
            bad += 1
            print("MISMATCH", inst.xs, [d["cuts"] for d in T], merged, win)
print(f"instances {n_inst:,}; sets with equal lowest withinss across several N: {sets:,}; merge != listing: {bad}")
