"""Lemmas 4, 5, 6 of docs/analysis/13 against the package's own tables.

For each instance and each k the tables that `best_for_k` fills are captured (the
package files are not touched: `_fill_layers` is wrapped in memory), then:

  L4   every cell of every layer of every processed range equals the smallest Sp2
       found by listing every partition of the prefix, with the state defined as
       in the lemma (thresholds recomputed here, not taken from the package)
  SK   every range the package skipped contains no partition into k groups
  L5   a partition reaches the table value of its final state  <=>  it is tight at
       every step
  L6   `_summarise_tied` (count, lowest withinss, count at lowest, chosen cuts)
       equals the same four things computed by listing the set M

  python t_table.py exhaustive | random [n]
"""
import os
import random
import sys
from fractions import Fraction as F
from itertools import combinations, product

sys.path.insert(0, os.environ["REVIEW_REPO"])
import omega_ckmeans._search as S                      # noqa: E402
from omega_ckmeans._grid import build_grid             # noqa: E402

from ref import Inst, describe                         # noqa: E402
from t_lemmas import Tally, build                      # noqa: E402

CAPTURED = []
_orig_fill = S._fill_layers


def _capturing_fill(u, k, n_sd, n_c, *rest):
    # rest is (rng,) up to version 2 of the search, (reach_sd, rng) from version 3.
    _orig_fill(u, k, n_sd, n_c, *rest)
    CAPTURED.append((k, n_sd, n_c, rest[-1]))


S._fill_layers = _capturing_fill
UNREACHED = S._UNREACHED


def check(inst, T):
    grid = build_grid([x / inst.scale for x in inst.xs], inst.U / inst.scale, inst.L / inst.scale,
                      decimals=len(str(inst.scale)) - 1)
    assert grid.xs == tuple(inst.xs) and grid.scale == inst.scale, "grid mismatch"
    problem = S.Problem(grid)
    u, g, nd = inst.u, inst.g, inst.nd
    assert problem.u == u and problem.g == g
    t = [-1] + inst.t                                   # t[r-1] is the lower end of range r
    for k in range(2, nd + 1):
        CAPTURED.clear()
        S.best_for_k(problem, k, k, False)
        by_low = {rng.low: (n_sd, n_c, rng) for _, n_sd, n_c, rng in CAPTURED}
        q = 0
        for x in g:
            from math import gcd
            q = gcd(q, x)
        # ranges r = 1..G+1 as the lemma defines them
        full = {}                                       # r -> list of complete partitions in range r
        for prefix in combinations(range(1, nd), k - 1):
            b = [0, *prefix, nd]
            W = max(u[a] - u[c - 1] for a, c in zip(b[:-1], b[1:]))
            r = next((i for i in range(1, len(t)) if t[i - 1] < W <= t[i]), len(t))
            full.setdefault(r, []).append(prefix)
        for r in range(1, len(t) + 1):
            low = t[r - 1]
            last = r == len(t)
            cap = inst.R if last else t[r]
            thr = None if last else t[r]
            if low not in by_low:
                T.check("SK   skipped range holds no partition into k groups", r not in full,
                        lambda: (inst.xs, inst.U, inst.L, k, r))
                continue
            n_sd, n_c, rng = by_low[low]
            T.check("L4a  range parameters (cap, qualifying cuts) as in the lemma",
                    rng.max_width == cap and rng.big == [0 if last else int(x >= thr) for x in g]
                    and rng.gq == [x // q for x in g],
                    lambda: (inst.xs, inst.U, inst.L, k, r))
            # ---- brute-force table
            table = {}
            members = {}                                # final state -> [(Sp2, prefix)]
            for m in range(1, k + 1):
                for bb in range(m, nd + 1):
                    for prefix in combinations(range(1, bb), m - 1):
                        b = [0, *prefix, bb]
                        widths = [u[a] - u[c - 1] for a, c in zip(b[:-1], b[1:])]
                        if max(widths) > cap:
                            continue
                        s = sum(g[a - 1] for a in prefix)
                        assert s % q == 0
                        c = 0 if last else sum(g[a - 1] >= thr for a in prefix)
                        f = int(max(widths) > low)
                        sp2 = sum(w * w for w in widths)
                        key = (m, bb, s // q, c, f)
                        if sp2 < table.get(key, UNREACHED):
                            table[key] = sp2
                        if m == k and bb == nd and f == 1:
                            members.setdefault((s // q, c), []).append((sp2, prefix))
            ok = True
            for m in range(1, k + 1):
                layer = rng.layers[m]
                expect = [[[[table.get((m, bb, s, c, f), UNREACHED) for f in (0, 1)]
                            for c in range(n_c + 1)] for s in range(n_sd + 1)] for bb in range(nd + 1)]
                if layer.tolist() != expect:
                    ok = False
            beyond = [key for key in table if key[2] > n_sd or key[3] > n_c]
            T.check("L4b  every cell of every layer == brute-force minimum Sp2", ok,
                    lambda: (inst.xs, inst.U, inst.L, k, r))
            T.check("L4c  no reachable state lies outside the allocated axes", not beyond,
                    lambda: (inst.xs, inst.U, inst.L, k, r, beyond[:3]))
            T.count("table cells compared", k * (nd + 1) * (n_sd + 1) * (n_c + 1) * 2)
            # ---- Lemma 5 and Lemma 6 on every final state
            for (s, c), items in members.items():
                value = table[(k, nd, s, c, 1)]
                M = []
                for sp2, prefix in items:
                    # walk the states of this partition and test tightness with the package's table
                    b = [0, *prefix, nd]
                    tight, ss, cc, ff, prev_val = True, 0, 0, 0, None
                    for m in range(1, k + 1):
                        w = u[b[m - 1]] - u[b[m] - 1]
                        if m > 1:
                            a = b[m - 1]
                            ss += g[a - 1] // q
                            cc += 0 if last else int(g[a - 1] >= thr)
                        ff = ff or int(w > low)
                        cur = int(rng.layers[m][b[m], ss, cc, ff])
                        if m > 1 and cur != prev_val + w * w:
                            tight = False
                        prev_val = cur
                    T.check("L5   reaches the table value <=> tight at every step",
                            (sp2 == value) == tight,
                            lambda: (inst.xs, inst.U, inst.L, k, r, prefix))
                    if sp2 == value:
                        M.append(prefix)
                wss = {p: describe(inst, p)["wss"] for p in M}
                low_w = min(wss.values())
                lowest = [p for p in M if wss[p] == low_w]
                chosen = max(tuple(inst.starts[b] for b in p) for p in lowest)
                got = S._summarise_tied(problem, rng, k, s, c)
                T.check("L6   _summarise_tied == listing the set M",
                        (got.n_tied, got.withinss, got.n_lowest_withinss, got.cuts)
                        == (len(M), low_w, len(lowest), chosen),
                        lambda: (inst.xs, inst.U, inst.L, k, r, s, c, got, len(M), low_w, len(lowest), chosen))
                T.count("partitions in the sets M", len(M))


def exhaustive():
    T = Tally()
    n_inst = 0
    bset = [0, 1, 3, 11]
    for nd in range(2, 6):
        rng = random.Random(200 + nd)
        for gaps in product([1, 2, 3, 5], repeat=nd - 1):
            for gu in bset:
                for gl in bset:
                    for mult in ([1] * nd, [rng.choice([1, 1, 2, 4]) for _ in range(nd)]):
                        check(build(gaps, gu, gl, mult), T)
                        n_inst += 1
    print(f"exhaustive family: {n_inst:,} instances (n' = 2..5, gaps in {{1,2,3,5}}, "
          f"boundary gaps in {bset}, 2 multiplicity patterns), every k = 2..n'")
    T.report()


def rand(n_inst, seed=5):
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
            scale = 10
            gaps = [rng.randint(1, 25) for _ in range(nd - 1)]
        gu = rng.choice([0, 0, rng.randint(1, 5), rng.choice(gaps), sum(gaps), 3 * sum(gaps)])
        gl = rng.choice([0, 0, rng.randint(1, 5), rng.choice(gaps), sum(gaps), 3 * sum(gaps)])
        mult = [rng.choice([1, 1, 1, 2, 3]) for _ in range(nd)]
        check(build(gaps, gu, gl, mult, scale), T)
        shapes[shape] = shapes.get(shape, 0) + 1
    print(f"random family: {n_inst:,} instances, n' = 2..9, every k = 2..n', shapes {shapes}")
    T.report()


if __name__ == "__main__":
    if sys.argv[1] == "exhaustive":
        exhaustive()
    else:
        rand(int(sys.argv[2]) if len(sys.argv) > 2 else 1500)
