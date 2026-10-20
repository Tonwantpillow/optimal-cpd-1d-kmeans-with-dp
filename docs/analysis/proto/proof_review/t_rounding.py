"""Section 8 of docs/analysis/13 (comparison after rounding to 12 decimals).

  python t_rounding.py bounds     the table of section 8.2 recomputed, next to a tighter bound
  python t_rounding.py counter    a constructed input (4 decimals, scores within 0..100) on which the
                                  package and the written tie rule give different answers
  python t_rounding.py floats [n] how often round(float Omega', 12) differs from the exactly rounded value,
                                  and whether the float key is monotone in Sp2
"""
import os
import math
import random
import sys
from decimal import ROUND_HALF_EVEN, Decimal, getcontext
from fractions import Fraction as F

sys.path.insert(0, os.environ["REVIEW_REPO"])
getcontext().prec = 60


def doc_bound(d, score_range, N):
    """Section 8.2 as written: dSp2 >= 1, sigma <= range / sqrt(2)."""
    s = score_range / math.sqrt(2)
    return 1 / (2 * (N - 1) * 10 ** (2 * d) * s * (1 + s) ** 2)


def tight_bound(d, score_range, N):
    """Same derivation with dSp2 >= 2 (parity) and sigma <= range / sqrt(N)."""
    s = score_range / math.sqrt(N)
    return 2 / (2 * (N - 1) * 10 ** (2 * d) * s * (1 + s) ** 2)


def bounds():
    print("rows of the table in section 8.2: bound as written | recomputed here | tighter bound (see docstring)")
    for d, rng, N, printed in [(1, 100, 14, "1.1e-9"), (2, 100, 8, "2.0e-11"), (2, 100, 14, "1.1e-11"),
                               (3, 100, 8, "2.0e-13"), (4, 5, 8, "9.8e-12")]:
        print(f"  d={d} range={rng:3} N={N:2}: printed {printed:8} recomputed {doc_bound(d, rng, N):.3e}"
              f"   tighter {tight_bound(d, rng, N):.3e}")
    print("largest N for which the bound as written exceeds 1e-12:")
    for d, rng in [(1, 100), (2, 100), (2, 5), (3, 100), (4, 5), (4, 100)]:
        ok = [N for N in range(2, 20001) if doc_bound(d, rng, N) > 1e-12]
        print(f"  d={d} range={rng:3}: " + (f"N <= {max(ok)}" if ok else "no N"))
    print("smallest value of the tighter bound over N = 2..200:")
    for d, rng in [(2, 100), (3, 100), (4, 5), (4, 100)]:
        lo = min((tight_bound(d, rng, N), N) for N in range(2, 201))
        print(f"  d={d} range={rng:3}: {lo[0]:.3e} at N={lo[1]}  -> "
              + ("guaranteed for every N <= 200" if lo[0] > 1e-12 else "not guaranteed"))


def exact_rounded(A, var):
    """Omega' = A / (1 + sqrt(var)) and Omega3, rounded half-even to 12 decimals from 60 digits."""
    sig = (Decimal(var.numerator) / Decimal(var.denominator)).sqrt()
    o3 = 1 / (1 + sig)
    op = Decimal(A.numerator) / Decimal(A.denominator) * o3
    q = Decimal("1e-12")
    return op.quantize(q, ROUND_HALF_EVEN), o3.quantize(q, ROUND_HALF_EVEN), op, o3


def counter():
    from itertools import combinations
    from omega_ckmeans import evaluate_partition, grade, optimal_partition
    from ref import Inst, describe, omega1

    # grid units of 0.0001; distinct scores A > B > x1 > x2 > x3 > x4
    T = 460000
    x4 = 39999
    x3, x2, x1 = x4 + 1, x4 + 2, x4 + 3
    B = x1 + (T - 2)
    A = B + T
    units = [A, B] + [x1] * 10 + [x2] * 10 + [x3, x4]
    scores = [v / 10000 for v in units]
    U, L, nl = 100.0, 0.0, 3
    print(f"scores ({len(scores)} values, 4 decimals): {sorted(set(scores), reverse=True)} "
          f"with multiplicities 1, 1, 10, 10, 1, 1;  U = {U}, L = {L}, |L| = {nl}")
    inst = Inst(units, 1000000, 0, 10000)

    # --- the written rule (docs/analysis/07 section 1) by listing every allowed partition
    def listing(restricted, Ns):
        rows = []
        for N in Ns:
            for prefix in inst.prefixes(N):
                d = describe(inst, prefix)
                e = evaluate_partition(scores, d["cuts"], nl, U, L)
                assert e.Theta == d["Theta"]
                if restricted and nl - N > d["Theta"]:
                    continue
                A_ = omega1(d["Theta"], nl - N) * d["o2"]
                ex = exact_rounded(A_, d["var"])
                rows.append(dict(cuts=d["cuts"], N=N, Sd=d["Sd"], Sp2=d["Sp2"], Theta=d["Theta"], wss=d["wss"],
                                 key_float=(round(e.omega_prime, 12), round(e.omega3, 12)),
                                 key_exact=(ex[0], ex[1]), op=ex[2], o3=ex[3], widths=d["widths"]))
        return rows

    def winner(rows, key):
        top = max(r[key] for r in rows)
        tied = [r for r in rows if r[key] == top]
        low = min(r["wss"] for r in tied)
        lowest = [r for r in tied if r["wss"] == low]
        return max(lowest, key=lambda r: r["cuts"]), tied, lowest

    for name, restricted, Ns, call in [
            ("optimal_partition(k=3)", False, [3], lambda: optimal_partition(scores, 3, nl, U, L)),
            ("grade (complete rule)", True, [1, 2, 3], lambda: grade(scores, ["A", "B", "C"], U, L))]:
        rows = listing(restricted, Ns)
        print(f"\n{name}: {len(rows)} allowed partitions listed")
        for key in ("key_float", "key_exact"):
            w, tied, lowest = winner(rows, key)
            how = "package evaluator, rounded" if key == "key_float" else "60-digit value, rounded"
            print(f"  written rule ({how}): cuts {w['cuts']}  N {w['N']}  n_tied {len(tied)}  "
                  f"lowest-withinss {len(lowest)}  withinss {float(w['wss']):.4f}")
            if key == "key_float":
                for r in sorted(tied, key=lambda r: r["Sp2"]):
                    print(f"      tied: cuts {r['cuts']} widths {r['widths']} Sd {r['Sd']} Sp2 {r['Sp2']} "
                          f"Theta {r['Theta']} withinss {float(r['wss']):.4f}")
                    print(f"            Omega3 = {str(r['o3'])[:24]}  Omega' = {str(r['op'])[:24]}  "
                          f"rounded key {r['key_float']}")
        got = call()
        ev = got.evaluation
        print(f"  package             : cuts {got.cuts}  N {len(got.cuts) + 1}  n_tied {got.n_tied}  "
              f"decided_by {got.decided_by}  Omega' {ev.omega_prime!r}")
        w, tied, _ = winner(rows, "key_float")
        print("  package == written rule:", (got.cuts, got.n_tied) == (w["cuts"], len(tied)))


def floats(n):
    from omega_ckmeans._evaluate import omega_terms
    rng = random.Random(4)
    mism = mono_bad = tested = pairs = 0
    worst = None
    for _ in range(n):
        N = rng.randint(2, 9)
        scale = rng.choice([1, 10, 100, 1000, 10000])
        widths = [rng.randint(0, 40 * scale) for _ in range(N)]
        sw, sp2 = sum(widths), sum(w * w for w in widths)
        nl = N + rng.randint(0, 3)
        Theta = rng.randint(0, N + 1)
        dmin = rng.randint(0, 5 * scale)
        dmax = dmin + rng.randint(1, 60 * scale)
        sd = rng.randint(dmin, dmax)
        o1, o2, o3, _ = omega_terms(N, nl, sw, sp2, sd, Theta, dmin, dmax, scale)
        key = (round(o1 * o2 * o3, 12), round(o3, 12))
        theta = nl - N
        e1 = F(1) if Theta == 0 else max(F(0), 1 - F(abs(Theta - theta), Theta))
        e2 = F(sd - dmin, dmax - dmin) if N >= 3 else F(1)
        if N < 3:
            assert o2 == 1.0
        var = F(N * sp2 - sw * sw, N * (N - 1) * scale * scale)
        ex = exact_rounded(e1 * e2, var)
        tested += 1
        if (Decimal(repr(key[0])), Decimal(repr(key[1]))) != (ex[0], ex[1]):
            mism += 1
            worst = worst or (N, scale, widths, nl, Theta, dmin, dmax, sd, key, (str(ex[0]), str(ex[1])))
        # monotonicity of the float key in Sp2 with everything else fixed (the step 8.1 needs)
        o1b, o2b, o3b, _ = omega_terms(N, nl, sw, sp2 + 2, sd, Theta, dmin, dmax, scale)
        keyb = (round(o1b * o2b * o3b, 12), round(o3b, 12))
        pairs += 1
        mono_bad += not (keyb[0] <= key[0] and keyb[1] <= key[1])
    print(f"random summaries: {tested:,}")
    print(f"  rounded float key differs from the exactly rounded key: {mism}  (first: {worst})")
    print(f"  Sp2 -> Sp2 + 2 with the rest fixed, float key grew in some component: {mono_bad} of {pairs:,}")


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "bounds":
        bounds()
    elif part == "counter":
        counter()
    else:
        floats(int(sys.argv[2]) if len(sys.argv) > 2 else 300000)
