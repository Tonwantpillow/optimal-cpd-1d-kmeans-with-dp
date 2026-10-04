"""Audit of the tie rule and the grade-letter placement (docs/analysis/07 sections 1 and 3).
Run from the repository root:  python docs/analysis/proto/audit_tie_and_letters.py <part>
  classlike [int|int12|dec1]  class-like synthetic data: how often ties occur, which step decides, how many students are affected
  step2                       does the "higher Ω3" step change anything on class-like data, compared with dropping it or with the older key
  small                       900 small datasets, every partition tried: tolerance margin, step variants, last step, Ω′ = 0
  stress                      adversarial data: number of tied partitions and run time
  criteria                    withinss compared with two other neutral criteria
  placement                   letter placement: the paper's printed results and the class-like cases where a choice is needed
  main                        the paper's four datasets, the real class data and the paper's Table 3
"""
import _paths, csv, json, os, random, sys, time, types
from collections import Counter
from itertools import combinations
import numpy as np
import omega_dp_proto as M
from omega_dp_proto import _omega, _withinss

r12 = lambda x: round(x, 12)


def letters(v_desc, cuts, K, U, L, variant="boundary"):
    """Index of the grade (0 = best) given to each group, or None when θ > Θ.
    boundary: boundary gaps first (wider first), then inner gaps (wider first)   <- the rule in 07
    widest  : widest qualifying gap first, wherever it is"""
    v = np.asarray(v_desc, float); b = [0, *cuts, len(v)]
    hi = [v[a] for a in b[:-1]]; lo = [v[c - 1] for c in b[1:]]; N = len(hi)
    W = max(h - l for h, l in zip(hi, lo))
    gaps = [U - hi[0]] + [lo[i] - hi[i + 1] for i in range(N - 1)] + [lo[-1] - L]
    theta = K - N; qual = [p for p in range(N + 1) if gaps[p] >= W - 1e-9]
    if theta > len(qual):
        return None, theta, qual, gaps, W
    if variant == "boundary":
        order = sorted(qual, key=lambda p: (0 if p in (0, N) else 1, -round(gaps[p], 9), -p))
    else:
        order = sorted(qual, key=lambda p: (-round(gaps[p], 9), -p))
    skip = set(order[:theta]); out = []; k = 0
    for gi in range(N):
        if gi in skip:
            k += 1
        out.append(k); k += 1
    return out, theta, qual, gaps, W


def per_student(cuts, grp, n):
    b = [0, *cuts, n]; out = np.empty(n, int)
    for g, (a, c) in zip(grp, zip(b[:-1], b[1:])):
        out[a:c] = g
    return out


def tied_set(values, K, U, L, mod=M, scale=100):
    """All partitions (over every number of grades) that tie on the module's key."""
    xs = np.sort(np.round(np.asarray(values, float) * scale).astype(np.int64))[::-1]; c = []
    for N in range(1, min(K, len(np.unique(xs))) + 1):
        r = mod.all_best_for_N(values, N, K, U, L, scale, "justified")
        if r is not None:
            c += [(r[0], N, cc) for cc in r[1]]
    if not c:
        return xs, None, []
    best = max(k for k, _, _ in c)
    return xs, best, [(N, cc) for k, N, cc in c if k == best]


def audit(values, K, U, L):
    xs, best, T = tied_set(values, K, U, L); n = len(xs); vd = xs / 100
    if not T:
        return dict(feasible=False)
    ws = {cc: _withinss(xs, cc) for _, cc in T}; wmin = min(ws.values()); T2 = [t for t in T if ws[t[1]] == wmin]
    N, chosen = max(T2, key=lambda t: t[1])
    st_of = lambda cc: per_student(cc, letters(vd, cc, K, U, L)[0], n)
    grp, theta, qual, gaps, W = letters(vd, chosen, K, U, L); st = per_student(chosen, grp, n)
    out = dict(feasible=True, omega=best[0], N=N, theta=theta, Theta=len(qual), n_tied=len(T), n_after_withinss=len(T2),
               cross_N=len({t[0] for t in T}) > 1, step="unique" if len(T) == 1 else ("withinss" if len(T2) == 1 else "cuts"))
    out["tie_students_affected"] = max([int((st_of(cc) != st).sum()) for _, cc in T if cc != chosen], default=0)
    out["last_step_dominates"] = all(not (st > st_of(cc)).any() for _, cc in T2 if cc != chosen)
    alt = max(T, key=lambda t: t[1])[1]                       # tie rule without withinss: cut positions only
    out["cuts_only_students"] = int((st_of(alt) != st).sum()) if alt != chosen else 0
    out["cuts_only_differs"] = alt != chosen
    out["placement_choice"] = 0 < theta < len(qual)
    gw = letters(vd, chosen, K, U, L, "widest")[0]; sw = per_student(chosen, gw, n)
    out["widest_students"] = int((sw != st).sum()); out["widest_dir"] = int(np.sign((sw - st).sum()))
    return out


def gen(rng, kind, n, decimals):
    if kind == "normal": x = rng.normal(62, 13, n)
    elif kind == "skew": x = 95 - rng.gamma(2.2, 9, n)
    elif kind == "bimodal": x = np.concatenate([rng.normal(45, 7, n // 2), rng.normal(75, 7, n - n // 2)])
    elif kind == "outlier": x = np.concatenate([rng.normal(60, 9, n - 2), [97, 18]])
    else: x = rng.uniform(30, 95, n)
    return np.clip(np.round(x, decimals), 1, 99)


KINDS = ("normal", "skew", "bimodal", "outlier", "uniform")
SUITES = {"int": (0, [20, 40, 80, 150, 300], [5, 8], 12), "int12": (0, [40, 80, 150], [12], 6), "dec1": (1, [40, 80, 139], [5, 8], 4)}


def suite(name):
    dec, sizes, Ks, seeds = SUITES[name]
    for seed in range(seeds):
        rng = np.random.default_rng(1000 + seed)
        for n in sizes:
            for kind in KINDS:
                v = gen(rng, kind, n, dec)
                for K in Ks:
                    yield seed, n, kind, K, v


def small_sets():
    random.seed(77)
    for it in range(900):
        n = random.randint(2, 12); kind = random.choice(["narrow", "int", "even", "dups", "half"])
        if kind == "narrow": base = random.randint(30, 80); v = [base + random.randint(0, 6) for _ in range(n)]
        elif kind == "int": v = [random.randint(10, 99) for _ in range(n)]
        elif kind == "even": s0 = random.randint(10, 40); d = random.choice([2, 5, 7]); v = [s0 + d * i for i in range(n)]
        elif kind == "dups": pool = [random.randint(20, 95) for _ in range(random.randint(2, 5))]; v = [random.choice(pool) for _ in range(n)]
        else: v = [random.randint(40, 190) / 2 for _ in range(n)]
        K = random.randint(1, 9); U = random.choice([100, 100, max(v), max(v) + random.randint(0, 30)]); L = random.choice([0, 0, min(v), max(0, min(v) - random.randint(0, 30))])
        yield v, K, U, L


def all_parts(v, K, U, L, scale=100):
    """Every allowed partition: (Ω1, Ω2, Ω3), -withinss, cuts, N."""
    xs = np.sort(np.round(np.asarray(v, float) * scale).astype(np.int64))[::-1]; n = len(xs)
    ok = [c for c in range(1, n) if xs[c - 1] != xs[c]]; R = int(xs[0] - xs[-1])
    gu = int(round(U * scale)) - int(xs[0]); gl = int(xs[-1]) - int(round(L * scale)); g = np.sort(xs[:-1] - xs[1:]); out = []
    for N in range(1, min(K, len(ok) + 1) + 1):
        Dmin = int(g[:N - 1].sum()); Dmax = int(g[::-1][:N - 1].sum())
        for cuts in combinations(ok, N - 1):
            b = [0, *cuts, n]; hi = [int(xs[a]) for a in b[:-1]]; lo = [int(xs[c - 1]) for c in b[1:]]
            w = [h - l for h, l in zip(hi, lo)]; d = [lo[i] - hi[i + 1] for i in range(N - 1)]; W = max(w)
            Th = int(gu >= W) + int(gl >= W) + sum(x >= W for x in d)
            o = _omega(N, K, R, sum(d), sum(x * x for x in w), Th, Dmin, Dmax, scale, "justified")
            if o is not None:
                out.append((o, -_withinss(xs, cuts), cuts, N))
    return xs, out


def variant_module(key_expr):
    """The same search with a different tie key (to compare rules)."""
    src = open(os.path.join(_paths.PROTO, "omega_dp_proto.py"), encoding="utf-8").read()
    old = "k3 = lambda o: (round(o[0] * o[1] * o[2], 12), round(o[2], 12))"
    assert src.count(old) == 1
    m = types.ModuleType("variant"); exec(compile(src.replace(old, "k3 = lambda o: " + key_expr), "variant", "exec"), m.__dict__)
    return m


def part_classlike(names):
    for name in names:
        rows = []; t0 = time.time()
        for seed, n, kind, K, v in suite(name):
            t = time.time(); r = audit(v, K, 100, 0); r.update(n=n, K=K, sec=time.time() - t); rows.append(r)
        F = [r for r in rows if r["feasible"]]; tied = [r for r in F if r["n_tied"] > 1]
        print(f"\n=== {name}: {len(rows)} datasets, cannot grade {len(rows) - len(F)}, slowest {max(r['sec'] for r in rows):.1f}s, total {time.time() - t0:.0f}s")
        print(f"  tied: {len(tied)} ({100 * len(tied) / len(F):.1f}%)   most tied partitions: {max(r['n_tied'] for r in F)}   ties across different numbers of grades: {sum(r['cross_N'] for r in F)}")
        print("  tied by (|L|, n) out of", Counter((r["K"], r["n"]) for r in F).most_common(1)[0][1], "each:", dict(sorted(Counter((r["K"], r["n"]) for r in tied).items())))
        print("  step that decides:", dict(Counter(r["step"] for r in F)))
        if tied:
            a = sorted(r["tie_students_affected"] for r in tied)
            print(f"  students whose grade depends on the tie rule, per tied dataset: median {a[len(a) // 2]}, most {a[-1]} (largest share of a class {max(r['tie_students_affected'] / r['n'] for r in tied):.2f})")
        last = [r for r in F if r["step"] == "cuts"]
        print(f"  last step reached: {len(last)}; chosen partition at least as good for every student: {sum(r['last_step_dominates'] for r in last)}")
        d = [r for r in tied if r["cuts_only_differs"]]
        print(f"  rule without the withinss step differs in {len(d)} of {len(tied)} tied datasets; most students affected {max([r['cuts_only_students'] for r in d], default=0)}")
        print(f"  best Ω′ = 0: {sum(r['omega'] == 0 for r in F)}")
        pc = [r for r in F if r["placement_choice"]]; wd = [r for r in F if r["widest_students"] > 0]
        print(f"  letter placement needs a choice (0 < θ < Θ): {len(pc)}; 'widest first' gives different letters in {len(wd)}, students affected {sorted(r['widest_students'] for r in wd)}, "
              f"lower grades than the rule in {sum(r['widest_dir'] > 0 for r in wd)}, higher in {sum(r['widest_dir'] < 0 for r in wd)}")


def part_step2():
    M0 = variant_module("(round(o[0] * o[1] * o[2], 12), 0.0)")                                         # no Ω3 step
    M1 = variant_module("(round(o[0] * o[1] * o[2], 12), round(o[1] * o[2], 12), round(o[2], 12))")     # older key Ω2×Ω3 then Ω3
    pick = lambda xs, T: max(T, key=lambda t: (-_withinss(xs, t[1]), t[1]))[1]
    tot = acts = d0 = d1 = 0; t0 = time.time()
    for name, seeds in (("int", 5), ("int12", 3), ("dec1", 2)):
        for seed, n, kind, K, v in suite(name):
            if seed >= seeds or (name != "int" and n > 80):
                continue
            xs, _, T = tied_set(v, K, 100, 0); _, _, T0 = tied_set(v, K, 100, 0, M0); _, _, T1 = tied_set(v, K, 100, 0, M1)
            a, b, c = pick(xs, T), pick(xs, T0), pick(xs, T1); tot += 1; acts += len(T0) != len(T); d0 += a != b; d1 += a != c
            if a != b:
                print(f"  differs: {name} seed={seed} n={n} {kind} |L|={K}: Ω′-tied {len(T0)}, after the Ω3 step {len(T)}; rule cuts={a}, without the step cuts={b}")
    print(f"class-like datasets: {tot}; the Ω3 step removes some Ω′-tied partitions in {acts}; result differs from 'no Ω3 step' in {d0}; differs from the older key (Ω2×Ω3, Ω3) in {d1}  [{time.time() - t0:.0f}s]")


def part_small():
    keys = {"rule (Ω′, Ω3, withinss, cuts)": lambda p: (r12(p[0][0] * p[0][1] * p[0][2]), r12(p[0][2]), p[1], p[2]),
            "no Ω3 step": lambda p: (r12(p[0][0] * p[0][1] * p[0][2]), p[1], p[2]),
            "older key (Ω′, Ω2×Ω3, Ω3, ...)": lambda p: (r12(p[0][0] * p[0][1] * p[0][2]), r12(p[0][1] * p[0][2]), r12(p[0][2]), p[1], p[2]),
            "Ω1 first": lambda p: (r12(p[0][0] * p[0][1] * p[0][2]), r12(p[0][0]), r12(p[0][2]), p[1], p[2])}
    names = list(keys); diff = {k: 0 for k in names[1:]}; sets = zero = step2 = step2_pos = mism = 0; zeroK = Counter(); noise = []; real = []; step = Counter(); last = dom = 0
    for v, K, U, L in small_sets():
        xs, P = all_parts(v, K, U, L)
        if not P:
            continue
        sets += 1; om = lambda p: p[0][0] * p[0][1] * p[0][2]; ch = {k: max(P, key=f) for k, f in keys.items()}; best = max(om(p) for p in P); z = r12(best) == 0; zero += z
        if z: zeroK[K] += 1
        noise += [best - om(p) for p in P if 0 < best - om(p) <= 1e-12]; real += [best - om(p) for p in P if best - om(p) > 1e-12]
        T = [p for p in P if r12(om(p)) == r12(best)]; acts = len({r12(p[0][2]) for p in T}) > 1; step2 += acts; step2_pos += acts and not z
        for k in names[1:]:
            diff[k] += ch[k][2] != ch[names[0]][2]
        r = M.grade(v, list("ABCDEFGHI")[:K], U, L); mism += r["cuts"] != ch[names[0]][2]
        a = audit(v, K, U, L); step[a["step"]] += 1
        if a["step"] == "cuts": last += 1; dom += a["last_step_dominates"]
    print(f"small datasets with an allowed partition: {sets}; prototype differs from trying every partition in {mism}")
    print(f"  best Ω′ = 0 in {zero}, by number of grades |L|: {dict(sorted(zeroK.items()))}")
    print(f"  differences at float-noise level between the best Ω′ and another partition: {len(noise)} (largest {max(noise):.2e}); smallest genuine difference {min(real):.2e}")
    print(f"  the Ω3 step decides something in {step2} datasets ({step2_pos} of them with best Ω′ > 0)")
    for k in names[1:]:
        print(f"  '{k}' picks a different partition in {diff[k]}")
    print(f"  step that decides: {dict(step)}; last step reached {last}, chosen at least as good for every student in {dom}")


def part_stress():
    cases = [("21 evenly spaced values", [i * 5 for i in range(21)]), ("50 evenly spaced values", list(range(50))), ("100 evenly spaced values", list(range(100))),
             ("alternating gaps 1,2 (60 values)", list(np.cumsum([1, 2] * 30))), ("alternating gaps 1,3 (40 values)", list(np.cumsum([1, 3] * 20))),
             ("5 identical clusters of 6", [c * 15 + 10 + j for c in range(5) for j in range(6)]), ("8 identical clusters of 5", [c * 11 + 5 + j for c in range(8) for j in range(5)]),
             ("each value twice, 40 evenly spaced", [30 + i for i in range(40) for _ in range(2)]),
             ("multiples of 5, 120 students", list(np.random.default_rng(5).choice(np.arange(20, 100, 5), 120))),
             ("multiples of 0.5, 120 students", list(np.random.default_rng(6).choice(np.arange(30, 95, 0.5), 120)))]
    most = 0; slow = 0; last = dom = 0
    for name, v in cases:
        for K in (5, 8, 12, 13):
            t = time.time()
            try:
                r = audit(v, K, 100, 0); sec = time.time() - t; most = max(most, r["n_tied"]); slow = max(slow, sec)
                last += r["step"] == "cuts"; dom += r["step"] == "cuts" and r["last_step_dominates"]
                msg = f"N={r['N']} Ω′={r['omega']:.4f} tied={r['n_tied']} after withinss={r['n_after_withinss']} step={r['step']}"
            except RuntimeError as e:
                msg = "ERROR " + str(e)
            print(f"  {name:<34} |L|={K:>2}: {time.time() - t:5.1f}s  {msg}", flush=True)
    print(f"most tied partitions {most}; slowest {slow:.1f}s; last step reached {last}, chosen at least as good for every student in {dom}")


def part_criteria():
    def l1(xs, cc):
        b = [0, *cc, len(xs)]; return sum(float(np.abs(xs[a:c] - np.median(xs[a:c])).sum()) for a, c in zip(b[:-1], b[1:]))
    biggest = lambda xs, cc: max(np.diff([0, *cc, len(xs)]))
    tied = s1 = s2 = 0; a1 = []; a2 = []
    for seed, n, kind, K, v in suite("int"):
        if seed >= 4:
            continue
        xs, _, T = tied_set(v, K, 100, 0); vd = xs / 100
        if len(T) < 2:
            continue
        tied += 1; T = [cc for _, cc in T]; st = lambda cc: per_student(cc, letters(vd, cc, K, 100, 0)[0], len(vd))
        a = max(T, key=lambda cc: (-_withinss(xs, cc), cc)); b = max(T, key=lambda cc: (-round(l1(xs, cc), 6), cc)); d = max(T, key=lambda cc: (-biggest(xs, cc), cc))
        s1 += a == b; s2 += a == d
        if a != b: a1.append(int((st(a) != st(b)).sum()))
        if a != d: a2.append(int((st(a) != st(d)).sum()))
    print(f"tied class-like datasets: {tied}")
    print(f"  absolute deviation from the group median picks the same partition as withinss in {s1}; when different, most students affected {max(a1, default=0)}")
    print(f"  'smallest largest group' picks the same partition as withinss in {s2}; when different, most students affected {max(a2, default=0)}")


def load_main():
    P = os.path.join(_paths.PROTO, "paper_data"); meta = json.load(open(os.path.join(P, "meta.json"))); S = {}; printed = {}
    for name, m in meta.items():
        rows = list(csv.DictReader(open(os.path.join(P, name + ".csv"), encoding="utf-8"))); v = [float(r["score"]) for r in rows]
        S[name] = (v, m["labels"], m["U"], m["L"]); printed[name] = {meth: [r[meth] for r in rows] for meth in m["reported"]}
    rows = list(csv.DictReader(open("data/wgp_manual.csv", encoding="utf-8")))
    S["real139"] = ([float(r["score"]) for r in rows], ["A", "B+", "B", "C+", "C", "D+", "D", "F"], 100, 0)
    S["table3"] = ([82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58, 57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50], ["A", "B", "C", "D", "F"], 100, 0)
    return S, printed


def part_placement():
    S, printed = load_main(); print("the paper's printed results (methods other than Z-score):")
    for name, meths in printed.items():
        v, lab, U, L = S[name]
        for meth, pl in meths.items():
            if meth.lower().startswith("z"):
                continue
            cuts = tuple(i for i in range(1, len(pl)) if pl[i] != pl[i - 1]); used = [pl[0]] + [pl[c] for c in cuts]; N = len(used)
            gb, theta, qual, gaps, W = letters(v, cuts, len(lab), U, L); gw = letters(v, cuts, len(lab), U, L, "widest")[0]
            pos = lambda p: "top" if p == 0 else ("bottom" if p == N else "inner")
            verdict = "θ > Θ, letters cannot be derived from this partition alone" if gb is None else f"boundary-first {'matches' if [lab[i] for i in gb] == used else 'DIFFERS'}, widest-first {'matches' if [lab[i] for i in gw] == used else 'DIFFERS'}"
            print(f"  {name} {meth:8} θ={theta} Θ={len(qual)} widest grade {W:.2f} qualifying {[(pos(p), round(float(gaps[p]), 2)) for p in qual]} skipped {[x for x in lab if x not in used]}: {verdict}")
    print("\nclass-like data (whole-number scores): cases where the two placements give different letters")
    kinds = Counter()
    for seed, n, kind, K, v in suite("int"):
        lab = "A B+ B C+ C D+ D F".split() if K == 8 else list("ABCDF")
        r = M.grade(v, lab, 100, 0); c = r["cuts"]; xs = np.sort(v)[::-1]; N = r["N"]
        gb, theta, qual, gaps, W = letters(xs, c, K, 100, 0); gw = letters(xs, c, K, 100, 0, "widest")[0]
        if not 0 < theta < len(qual):
            continue
        pos = lambda p: "top" if p == 0 else ("bottom" if p == N else "inner"); kinds[(theta, tuple(sorted(pos(p) for p in qual)))] += 1
        if gb != gw:
            print(f"  n={n} {kind} |L|={K}: skip {theta}; qualifying {[(pos(p), float(gaps[p])) for p in qual]}; widest grade {float(W)}; sizes {np.diff([0, *c, len(xs)]).tolist()}\n"
                  f"     rule  : {' '.join(lab[i] for i in gb)}\n     widest: {' '.join(lab[i] for i in gw)}")
    print("cases needing a choice, by (grades to skip, kinds of qualifying gaps):", dict(sorted(kinds.items())))


def part_main():
    S, _ = load_main()
    for name, (v, lab, U, L) in S.items():
        t = time.time(); r = audit(v, len(lab), U, L)
        print(f"  {name:8} n={len(v):3} |L|={len(lab)} N={r['N']} Ω′={r['omega']:.4f} θ={r['theta']} Θ={r['Theta']} tied={r['n_tied']} step={r['step']} placement needs a choice={r['placement_choice']}  [{time.time() - t:.1f}s]")


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else ""
    if part == "classlike": part_classlike(sys.argv[2:] or list(SUITES))
    elif part == "step2": part_step2()
    elif part == "small": part_small()
    elif part == "stress": part_stress()
    elif part == "criteria": part_criteria()
    elif part == "placement": part_placement()
    elif part == "main": part_main()
    else: print(__doc__)
