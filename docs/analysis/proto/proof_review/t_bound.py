"""Section 8.2: the lower bound on |Omega3(P) - Omega3(Q)| for two partitions of one class
(same range, Sd, c) with different Sp2, tested as a predicate on every such pair of small instances.

  bound as written : 1 / (2 (N-1) 10^(2d) s (1+s)^2),  s = R / sqrt(2)
  tighter bound    : 2 / (2 (N-1) 10^(2d) s (1+s)^2),  s = R / sqrt(N)
with R = (highest - lowest score) in score units (R <= U - L, so the bound with U - L is weaker still).
Also reported: the smallest ratio  actual difference / bound  (how much slack the bound has).

  python t_bound.py [n_instances]
"""
import random
import sys
from decimal import Decimal, getcontext

from ref import describe
from t_lemmas import build

getcontext().prec = 50
rng = random.Random(21)
n_inst = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
pairs = bad_doc = bad_tight = 0
min_ratio_doc = min_ratio_tight = None
for _ in range(n_inst):
    nd = rng.randint(3, 9)
    scale = rng.choice([1, 10, 100])
    kind = rng.choice(["small", "wide", "one huge", "mixed"])
    if kind == "small":
        gaps = [rng.randint(1, 3) for _ in range(nd - 1)]
    elif kind == "wide":
        gaps = [rng.randint(1, 40 * scale) for _ in range(nd - 1)]
    elif kind == "one huge":
        gaps = [rng.randint(1, 2) for _ in range(nd - 1)]
        gaps[rng.randrange(nd - 1)] = rng.randint(30 * scale, 90 * scale)
    else:
        gaps = [rng.choice([1, 1, 2, rng.randint(1, 30 * scale)]) for _ in range(nd - 1)]
    inst = build(gaps, rng.choice([0, 1, sum(gaps)]), rng.choice([0, 1, sum(gaps)]), [1] * nd, scale)
    R = Decimal(inst.R) / scale
    tinf = inst.t + [float("inf")]
    for N in range(2, nd + 1):
        classes = {}
        for p in inst.prefixes(N):
            d = describe(inst, p)
            r = next(i for i, t in enumerate(tinf) if d["W"] <= t)
            c = sum(x >= tinf[r] for x in d["gaps"])
            classes.setdefault((r, d["Sd"], c), {})[d["Sp2"]] = d["var"]
        sd = R / Decimal(2).sqrt()
        st = R / Decimal(N).sqrt()
        doc = 1 / (2 * (N - 1) * Decimal(scale) ** 2 * sd * (1 + sd) ** 2)
        tight = 2 / (2 * (N - 1) * Decimal(scale) ** 2 * st * (1 + st) ** 2)
        for members in classes.values():
            sp2s = sorted(members)
            for lo, hi in zip(sp2s[:-1], sp2s[1:]):
                o3 = lambda v: 1 / (1 + (Decimal(v.numerator) / Decimal(v.denominator)).sqrt())
                diff = o3(members[lo]) - o3(members[hi])
                pairs += 1
                bad_doc += diff < doc
                bad_tight += diff < tight
                min_ratio_doc = min(diff / doc, min_ratio_doc or diff / doc)
                min_ratio_tight = min(diff / tight, min_ratio_tight or diff / tight)
print(f"instances {n_inst:,}; pairs in one class with adjacent different Sp2: {pairs:,}")
print(f"  difference below the bound as written: {bad_doc};  smallest difference / bound = {float(min_ratio_doc):.2f}")
print(f"  difference below the tighter bound:    {bad_tight};  smallest difference / bound = {float(min_ratio_tight):.2f}")
