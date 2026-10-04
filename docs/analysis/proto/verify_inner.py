"""Check the exact Ω′ search against trying every partition (exact integer arithmetic),
for the plain objective and for the constrained scoring modes, then time it on the real data."""
import _paths, csv, math, random, time, numpy as np
from itertools import combinations
from omega_dp_proto import omega_dp, _omega

def brute(v, N, K, U, L, mode="plain", scale=100):
    xs = np.sort(np.round(np.asarray(v, float) * scale).astype(np.int64))[::-1]; n = len(xs)
    ok = [c for c in range(1, n) if xs[c - 1] != xs[c]]
    if len(ok) < N - 1: return None
    g = np.sort(xs[:-1] - xs[1:]); Dmin = int(g[:N - 1].sum()); Dmax = int(g[::-1][:N - 1].sum())
    R = int(xs[0] - xs[-1]); gu = int(round(U * scale)) - int(xs[0]); gl = int(xs[-1]) - int(round(L * scale)); best = None
    for cuts in combinations(ok, N - 1):
        b = [0, *cuts, n]; hi = [int(xs[a]) for a in b[:-1]]; lo = [int(xs[c - 1]) for c in b[1:]]
        w = [h - l for h, l in zip(hi, lo)]; d = [lo[i] - hi[i + 1] for i in range(N - 1)]; W = max(w)
        Th = int(gu >= W) + int(gl >= W) + sum(x >= W for x in d)
        o = _omega(N, K, R, sum(d), sum(x * x for x in w), Th, Dmin, Dmax, scale, mode)
        if o is None: continue
        val = o[0] * o[1] * o[2]; best = val if best is None else max(best, val)
    return best

def gen(kind, n):
    if kind == "int": return [random.randint(20, 95) for _ in range(n)]
    if kind == "half": return [random.randint(40, 190) / 2 for _ in range(n)]
    if kind == "dec": return [round(random.uniform(10, 99), 2) for _ in range(n)]
    if kind == "even": return [10 + 5 * i for i in range(n)]
    cs = [random.randint(15, 90) for _ in range(random.randint(2, 4))]
    return [min(100, max(0, random.choice(cs) + random.randint(-3, 3))) for _ in range(n)]

if __name__ == "__main__":
    random.seed(11)
    for mode, reps in (("plain", 700), ("justified", 260), ("strict", 260), ("patched", 260)):
        cases = bad = 0
        for it in range(reps):
            n = random.randint(3, 16 if mode == "plain" else 14); v = gen(random.choice(["int", "half", "dec", "clumpy", "even"]), n)
            K = random.randint(2, 9); U = random.choice([100, 100, max(v), 110]); L = random.choice([0, 0, min(v)])
            for N in range(1, min(K, len(set(v))) + 1):
                bf = brute(v, N, K, U, L, mode); r = omega_dp(v, N, K, U, L, mode=mode); cases += 1
                if (bf is None) != (r is None) or (bf is not None and abs(bf - r["omega"]) > 1e-12):
                    bad += 1; print("MISMATCH", mode, it, N, bf, r)
        print(f"mode={mode:<9} {cases} cases, {bad} mismatches")
    s = [float(r["score"]) for r in csv.DictReader(open("data/wgp_manual.csv", encoding="utf-8"))]
    print("\nreal data: 139 scores, |L|=8, U=100, L=0")
    for N in range(1, 9):
        t = time.time(); r = omega_dp(s, N, 8, 100, 0); dt = time.time() - t
        b = [0, *r["cuts"], len(s)]
        print(f" N={N}: Ω′={r['omega']:.4f} (Ω1={r['o1']:.2f} Ω2={r['o2']:.3f} Ω3={r['o3']:.3f}) {dt:5.1f}s sizes={np.diff(b).tolist()}")
    t = time.time(); bf = brute(s, 5, 8, 100, 0)
    print(f" try-all at N=5 ({math.comb(118, 4):,} partitions): {bf:.10f}  [{time.time() - t:.0f}s]  vs search {omega_dp(s, 5, 8, 100, 0)['omega']:.10f}")
