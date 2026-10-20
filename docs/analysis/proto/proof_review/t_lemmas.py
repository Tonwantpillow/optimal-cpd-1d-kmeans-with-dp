"""Lemmas 1, 2, 3, 7, 8 of docs/analysis/13 tested as exact predicates on every
contiguous partition of small instances. No package code is used.

  python t_lemmas.py selftest      comparator against 60-digit decimals
  python t_lemmas.py exhaustive    every gap vector over a small alphabet, n' = 1..6
  python t_lemmas.py random [n]    random instances, n' up to 9, wider gaps, decimals
"""
import random
import sys
from decimal import Decimal, getcontext
from fractions import Fraction as F
from itertools import product

from ref import Inst, cmp_kappa, cmp_omega, describe, omega1, sgn

getcontext().prec = 70


class Tally:
    def __init__(self):
        self.n = {}
        self.bad = {}
        self.first = {}

    def check(self, name, ok, witness=None):
        self.n[name] = self.n.get(name, 0) + 1
        if not ok:
            self.bad[name] = self.bad.get(name, 0) + 1
            self.first.setdefault(name, witness() if callable(witness) else witness)

    def count(self, name, k=1):
        self.n[name] = self.n.get(name, 0) + k

    def report(self):
        for name in sorted(self.n):
            line = f"  {name:58} checked {self.n[name]:>10,}  failed {self.bad.get(name, 0)}"
            print(line)
            if name in self.first:
                print("     first failure:", self.first[name])


def range_of(inst, W):
    """Every r in 1..G+1 with t_(r-1) < W <= t_r (Lemma 2 says exactly one)."""
    t = [-1] + inst.t + [float("inf")]
    return [r for r in range(1, len(t)) if t[r - 1] < W <= t[r]]


def check_instance(inst, T, label_counts=None):
    nd = inst.nd
    everything = []                                    # every partition, every N
    for N in range(1, nd + 1):
        parts = [describe(inst, p) for p in inst.prefixes(N)]
        everything += parts
        T.count("partitions examined", len(parts))
        # ---- Lemma 1 (first half): sum of widths + Sd = R
        for d in parts:
            T.check("L1a  sum(widths) + Sd == R", sum(d["widths"]) + d["Sd"] == inst.R,
                    lambda: (inst.xs, d["prefix"]))
        # ---- Lemma 2: exactly one range, and Theta = beta_r + c_r
        tinf = inst.t + [float("inf")]
        for d in parts:
            rs = range_of(inst, d["W"])
            ok = len(rs) == 1
            T.check("L2a  exactly one range r", ok, lambda: (inst.xs, inst.U, inst.L, d["prefix"]))
            if not ok:
                continue
            r = rs[0]
            tr = tinf[r - 1]
            beta = int(inst.gu >= tr) + int(inst.gl >= tr)
            c = sum(x >= tr for x in d["gaps"])
            d["r"], d["c"] = r, c
            T.check("L2b  Theta == beta_r + c_r", d["Theta"] == beta + c,
                    lambda: (inst.xs, inst.U, inst.L, d["prefix"], d["Theta"], beta, c))
        labels = label_counts if label_counts is not None else range(max(1, N), 2 * nd + 4)
        for num_labels in labels:
            if num_labels < N:
                continue
            theta = num_labels - N
            # ---- Lemma 1: Omega' and Omega3 are functions of (Sd, Sp2, Theta)
            seen = {}
            for d in parts:
                val = (omega1(d["Theta"], theta), d["o2"], d["var"])
                key = (d["Sd"], d["Sp2"], d["Theta"])
                prev = seen.setdefault(key, val)
                T.check("L1b  (Sd,Sp2,Theta) fixes Omega1, Omega2, sigma^2", prev == val,
                        lambda: (inst.xs, inst.U, inst.L, num_labels, N, key))
            if N < 2:
                continue
            # ---- Lemma 3: same (r, Sd, c_r), Sp2(P) < Sp2(Q)  =>  kappa(P) > kappa(Q), strictly
            classes = {}
            for d in parts:
                classes.setdefault((d["r"], d["Sd"], d["c"]), {})[d["Sp2"]] = d
            for members in classes.values():
                sp2s = sorted(members)
                for lo, hi in zip(sp2s[:-1], sp2s[1:]):
                    P, Q = members[lo], members[hi]
                    aP = omega1(P["Theta"], theta) * P["o2"]
                    aQ = omega1(Q["Theta"], theta) * Q["o2"]
                    T.check("L3   smaller Sp2 => strictly larger kappa (exact)",
                            cmp_kappa((aP, P["var"]), (aQ, Q["var"])) > 0,
                            lambda: (inst.xs, inst.U, inst.L, num_labels, P["prefix"], Q["prefix"]))
                    T.check("L3'  ... and Omega'(P) >= Omega'(Q), Omega3(P) > Omega3(Q)",
                            cmp_omega(aP, P["var"], aQ, Q["var"]) >= 0 and P["var"] < Q["var"],
                            lambda: (inst.xs, inst.U, inst.L, num_labels, P["prefix"], Q["prefix"]))
                    # used by section 8.2: integers Sp2 in one class differ by at least 1
                    T.check("S8   same class: Sp2 differ by an even number >= 2",
                            (hi - lo) % 2 == 0, lambda: (inst.xs, P["prefix"], Q["prefix"]))
    # ---- Lemma 7: equal withinss, different partitions => a first differing cut exists
    by_wss = {}
    for d in everything:
        by_wss.setdefault(d["wss"], []).append(d["cuts"])
    for cuts in by_wss.values():
        for i in range(len(cuts)):
            for j in range(i + 1, len(cuts)):
                a, b = cuts[i], cuts[j]
                m = min(len(a), len(b))
                T.check("L7   equal withinss => first differing cut exists", a[:m] != b[:m],
                        lambda: (inst.xs, a, b))
    # strict refinement lowers withinss (the step Lemma 7 rests on)
    by_cuts = {d["cuts"]: d["wss"] for d in everything}
    for cuts, w in by_cuts.items():
        if cuts:
            T.check("L7'  dropping the last cut raises withinss strictly", by_cuts[cuts[:-1]] > w,
                    lambda: (inst.xs, cuts))
    # ---- Lemma 8: an allowed partition exists  <=>  |L| <= 2n'+1
    for num_labels in range(1, 2 * nd + 5):
        exists = any(num_labels - d["N"] <= d["Theta"] for d in everything if d["N"] <= num_labels)
        T.check("L8   allowed partition exists <=> |L| <= 2n'+1", exists == (num_labels <= 2 * nd + 1),
                lambda: (inst.xs, inst.U, inst.L, num_labels))
        # the bound used in the proof
    for d in everything:
        T.check("L8'  Theta <= N + 1", d["Theta"] <= d["N"] + 1, lambda: (inst.xs, d["prefix"]))


def build(gaps, gu, gl, mult, scale=1):
    u = [0]
    for g in gaps:
        u.append(u[-1] - g)
    low = u[-1]
    u = [x - low for x in u]                           # lowest distinct score at 0
    xs = [x for x, m in zip(u, mult) for _ in range(m)]
    return Inst(xs, u[0] + gu, -gl, scale)


def selftest():
    rng = random.Random(1)
    bad = 0
    for _ in range(200000):
        A1 = F(rng.randint(0, 12), rng.randint(1, 12))
        A2 = F(rng.randint(0, 12), rng.randint(1, 12))
        v1 = F(rng.randint(0, 40), rng.randint(1, 12))
        v2 = F(rng.randint(0, 40), rng.randint(1, 12))
        if rng.random() < 0.2:
            A2 = A1
        if rng.random() < 0.2:
            v2 = v1
        d = lambda A, v: (Decimal(A.numerator) / Decimal(A.denominator)) / \
            (1 + (Decimal(v.numerator) / Decimal(v.denominator)).sqrt())
        diff = d(A1, v1) - d(A2, v2)
        want = 0 if abs(diff) < Decimal("1e-50") else (1 if diff > 0 else -1)
        bad += want != cmp_omega(A1, v1, A2, v2)
    print("comparator self-test, 200,000 random pairs, disagreements with 70-digit decimals:", bad)


def exhaustive():
    T = Tally()
    n_inst = 0
    bset = [0, 1, 3, 11]
    for nd in range(1, 7):
        rng = random.Random(100 + nd)
        for gaps in product([1, 2, 3, 5], repeat=nd - 1):
            mults = [[1] * nd, [2] * nd, [rng.choice([1, 1, 2, 4]) for _ in range(nd)]]
            for gu in bset:
                for gl in bset:
                    for mult in mults:
                        check_instance(build(gaps, gu, gl, mult), T)
                        n_inst += 1
    print(f"exhaustive family: {n_inst:,} instances (n' = 1..6, gaps in {{1,2,3,5}}, "
          f"boundary gaps in {bset}, 3 multiplicity patterns, |L| = N..2n'+3)")
    T.report()


def rand(n_inst, seed=7):
    T = Tally()
    rng = random.Random(seed)
    shapes = {}
    for _ in range(n_inst):
        nd = rng.randint(2, 9)
        shape = rng.choice(["equal", "one huge", "small", "wide", "two values", "decimals"])
        scale = 1
        if shape == "equal":
            gaps = [rng.choice([1, 2, 5])] * (nd - 1)
        elif shape == "one huge":
            gaps = [rng.randint(1, 3) for _ in range(nd - 1)]
            gaps[rng.randrange(nd - 1)] = rng.randint(20, 60)
        elif shape == "small":
            gaps = [rng.randint(1, 3) for _ in range(nd - 1)]
        elif shape == "wide":
            gaps = [rng.randint(1, 30) for _ in range(nd - 1)]
        elif shape == "two values":
            a, b = rng.randint(1, 4), rng.randint(5, 12)
            gaps = [rng.choice([a, b]) for _ in range(nd - 1)]
        else:
            scale = rng.choice([2, 10, 100])
            gaps = [rng.randint(1, 4 * scale) for _ in range(nd - 1)]
        gu = rng.choice([0, 0, rng.randint(1, 5), rng.choice(gaps), sum(gaps), 3 * sum(gaps)])
        gl = rng.choice([0, 0, rng.randint(1, 5), rng.choice(gaps), sum(gaps), 3 * sum(gaps)])
        mult = [rng.choice([1, 1, 1, 2, 3]) for _ in range(nd)]
        labels = sorted({rng.randint(1, 2 * nd + 3) for _ in range(4)})
        check_instance(build(gaps, gu, gl, mult, scale), T, labels)
        shapes[shape] = shapes.get(shape, 0) + 1
    print(f"random family: {n_inst:,} instances, n' = 2..9, shapes {shapes}")
    T.report()


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "selftest":
        selftest()
    elif part == "exhaustive":
        exhaustive()
    else:
        rand(int(sys.argv[2]) if len(sys.argv) > 2 else 3000)
