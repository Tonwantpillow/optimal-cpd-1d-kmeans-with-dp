"""Search for inputs whose tied set (complete rule) contains partitions with different N, then
compare the package with the exact rule (ref.py) and with the repository's brute force on them.

  python t_cross_n_search.py <n_random_cases> [seed]
"""
import os
import random
import sys

sys.path.insert(0, os.environ["REVIEW_REPO"])
sys.path.insert(0, os.path.join(os.environ["REVIEW_REPO"], "tests"))
import exhaustive as EX                                 # noqa: E402
from omega_ckmeans import grade                         # noqa: E402

from ref import Inst, best_exact, cmp_kappa, describe, omega1   # noqa: E402

rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
n = int(sys.argv[1])
found = same_len_prefix = bad = graded = 0
examples = []
for _ in range(n):
    v, nl, U, L = EX.random_small_case(rng)
    nd = len(set(v))
    cands = []
    for k in range(1, min(nl, nd) + 1):
        cands += EX.ranked(v, k, nl, U, L, True)
    if not cands:
        continue
    graded += 1
    top = max(c[0][0] for c in cands)
    tied = [c for c in cands if c[0][0] == top]
    if len({len(c[1]) for c in tied}) < 2:
        continue
    found += 1
    # exact rule
    inst = Inst([round(x * 100) for x in v], round(U * 100), round(L * 100), 100)
    desc = [describe(inst, p) for N in range(1, nd + 1) for p in inst.prefixes(N)]
    recs = [(omega1(x["Theta"], nl - x["N"]) * x["o2"], x["var"], x["wss"], x["cuts"])
            for x in desc if x["N"] <= nl and nl - x["N"] <= x["Theta"]]
    win, n_tied, n_low = best_exact(recs)
    decided = "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position")
    exact_tied = [x for x in recs if cmp_kappa((x[0], x[1]), (win[0], win[1])) == 0]
    lowest = [x for x in exact_tied if x[2] == win[2]]
    same_len_prefix += len({len(x[3]) for x in lowest}) > 1
    r = grade(v, list(range(nl)), U, L)
    b = EX.summarise(cands)
    ok = (r.cuts, r.n_tied, r.decided_by) == (win[3], n_tied, decided) == (b["cuts"], b["n_tied"], b["decided_by"])
    bad += not ok
    if len(examples) < 4 or not ok:
        examples.append((sorted(v, reverse=True), nl, U, L, "tied N:", sorted({len(x[3]) + 1 for x in exact_tied}),
                         "kappa:", (float(win[0]) / (1 + float(win[1]) ** .5), 1 / (1 + float(win[1]) ** .5)),
                         "package:", (r.cuts, r.n_tied, r.decided_by), "exact:", (win[3], n_tied, decided), "ok" if ok else "MISMATCH"))
print(f"random small cases with an allowed partition: {graded:,}")
print(f"  tied set spans several N: {found}; of these the lowest-withinss set spans several N: {same_len_prefix}")
print(f"  package != exact rule or != repository brute force: {bad}")
for e in examples[:8]:
    print("   ", e)
