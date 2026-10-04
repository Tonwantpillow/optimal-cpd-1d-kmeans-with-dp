"""Check the complete rule (outer rule θ <= Θ, tie-breaking, feasibility) against trying every partition,
then print the final grading of the main datasets.  Run from the repository root."""
import _paths, csv, json, os, random, time, numpy as np
from itertools import combinations
from omega_dp_proto import grade, place_labels, _omega, _withinss

def brute_grade(v, K, U, L, scale=100):
    xs = np.sort(np.round(np.asarray(v, float) * scale).astype(np.int64))[::-1]; n = len(xs)
    ok = [c for c in range(1, n) if xs[c - 1] != xs[c]]; R = int(xs[0] - xs[-1])
    gu = int(round(U * scale)) - int(xs[0]); gl = int(xs[-1]) - int(round(L * scale)); g = np.sort(xs[:-1] - xs[1:]); best = None
    for N in range(1, min(K, len(ok) + 1) + 1):
        Dmin = int(g[:N - 1].sum()); Dmax = int(g[::-1][:N - 1].sum())
        for cuts in combinations(ok, N - 1):
            b = [0, *cuts, n]; hi = [int(xs[a]) for a in b[:-1]]; lo = [int(xs[c - 1]) for c in b[1:]]
            w = [h - l for h, l in zip(hi, lo)]; d = [lo[i] - hi[i + 1] for i in range(N - 1)]; W = max(w)
            Th = int(gu >= W) + int(gl >= W) + sum(x >= W for x in d)
            o = _omega(N, K, R, sum(d), sum(x * x for x in w), Th, Dmin, Dmax, scale, "justified")
            if o is None: continue
            key = ((round(o[0] * o[1] * o[2], 12), round(o[2], 12)), -_withinss(xs, cuts), cuts)
            if best is None or key > best: best = key
    return best

if __name__ == "__main__":
    random.seed(77); t0 = time.time(); st = dict(cases=0, mismatch=0, cannot_grade=0, best_is_zero=0, tied=0)
    for it in range(900):
        n = random.randint(2, 12); kind = random.choice(["narrow", "int", "even", "dups", "half"])
        if kind == "narrow": base = random.randint(30, 80); v = [base + random.randint(0, 6) for _ in range(n)]
        elif kind == "int": v = [random.randint(10, 99) for _ in range(n)]
        elif kind == "even": s0 = random.randint(10, 40); d = random.choice([2, 5, 7]); v = [s0 + d * i for i in range(n)]
        elif kind == "dups": pool = [random.randint(20, 95) for _ in range(random.randint(2, 5))]; v = [random.choice(pool) for _ in range(n)]
        else: v = [random.randint(40, 190) / 2 for _ in range(n)]
        K = random.randint(1, 9); U = random.choice([100, 100, max(v), max(v) + random.randint(0, 30)]); L = random.choice([0, 0, min(v), max(0, min(v) - random.randint(0, 30))])
        bf = brute_grade(v, K, U, L); r = grade(v, list("ABCDEFGHI")[:K], U, L); st["cases"] += 1
        assert (bf is None) == (2 * len(set(v)) + 1 < K), "feasibility rule violated"
        if bf is None or r is None:
            st["cannot_grade"] += bf is None; st["mismatch"] += (bf is None) != (r is None); continue
        if r["cuts"] != bf[2] or abs(r["omega"] - bf[0][0]) > 1e-12: st["mismatch"] += 1; print("MISMATCH", v, K, U, L)
        st["best_is_zero"] += bf[0][0] == 0; st["tied"] += r["n_tied"] > 1
    print(st, f"[{time.time() - t0:.0f}s]")

    P = os.path.join(_paths.PROTO, "paper_data"); meta = json.load(open(os.path.join(P, "meta.json"))); ok = tot = 0
    for name, m in meta.items():
        rows = list(csv.DictReader(open(os.path.join(P, name + ".csv"), encoding="utf-8"))); v = [float(r["score"]) for r in rows]
        for meth in m["reported"]:
            lab = [r[meth] for r in rows]; cuts = tuple(i for i in range(1, len(lab)) if lab[i] != lab[i - 1])
            got = place_labels(v, cuts, m["labels"], m["U"], m["L"])
            if got is None: continue
            tot += 1; ok += got == [lab[0]] + [lab[c] for c in cuts]
    T3 = [82,80,76,75,72,70,69,69,68,68,67,65,65,62,61,59,58,57,57,57,56,56,55,54,53,52,52,51,50,50]
    for cuts, used in (((2, 4, 13), ["A", "B", "C", "D"]), ((4, 13), ["B", "C", "D"])):
        tot += 1; ok += place_labels(T3, cuts, ["A", "B", "C", "D", "F"], 100, 0) == used
    rows = list(csv.DictReader(open("data/wgp_manual.csv", encoding="utf-8"))); v = [float(r["score"]) for r in rows]; g2 = [r["grade_iter2"] for r in rows]
    G8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]; cuts = tuple(i for i in range(1, len(g2)) if g2[i] != g2[i - 1])
    tot += 1; ok += place_labels(v, cuts, G8, 100, 0) == [g2[0]] + [g2[c] for c in cuts]
    print(f"grade-letter placement vs the paper's printed grades and the manual grading: {ok}/{tot}")

    S = {k: ([float(r["score"]) for r in csv.DictReader(open(os.path.join(P, k + ".csv"), encoding="utf-8"))], m["labels"], m["U"], m["L"]) for k, m in meta.items()}
    S["real139"] = (v, G8, 100, 0); S["table3"] = (T3, ["A", "B", "C", "D", "F"], 100, 0)
    for name, (v, lab, U, L) in S.items():
        t = time.time(); r = grade(v, lab, U, L); xs = np.sort(np.round(np.array(v, float), 2))[::-1]; b = [0, *r["cuts"], len(xs)]
        print(f"{name:<8} Ω′={r['omega']:.4f} N={r['N']} tied={r['n_tied']} {time.time() - t:4.1f}s  " + "  ".join(f"{g}:[{xs[a]:g}..{xs[c - 1]:g}] {c - a}" for g, a, c in zip(r["grades_used"], b[:-1], b[1:])))
