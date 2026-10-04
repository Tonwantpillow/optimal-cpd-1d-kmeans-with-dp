"""Outer layer experiment: which rule should pick the number of grades?
All rules use the same exact inner search; they differ in which partitions are allowed.
  free      : highest Ω′ over every N
  justified : unused grades may not outnumber qualifying gaps   (θ <= Θ)
  strict    : unused grades must equal qualifying gaps          (θ  = Θ)
  patched   : "grades unused although no gap qualifies" is scored Ω1 = 0
The Ω′ printed is always the paper's unmodified Ω′ of the chosen partition.
Usage: python docs/analysis/proto/outer_rules.py [--robust]"""
import _paths, csv, json, os, sys, time, numpy as np
from omega_dp_proto import omega_dp
from optimal_cpd_omega_prime import calculate_omega_prime

def pick(v, K, U, L, mode):
    best = None
    for N in range(1, min(K, len(set(np.round(v, 2)))) + 1):
        r = omega_dp(v, N, K, U, L, mode=mode)
        if r is None: continue
        r.setdefault("key", (round(r["omega"], 12), round(r["o2"] * r["o3"], 12)))
        if best is None or r["key"] >= best[1]["key"]: best = (N, r)          # ties -> more grades
    if best is None: return None
    N, r = best; vs = np.sort(np.round(np.array(v, float), 2))[::-1]
    return N, calculate_omega_prime(vs, r["cuts"], K, U, L), np.diff([0, *r["cuts"], len(vs)]).tolist(), r["cuts"]

def datasets():
    S = {}; P = os.path.join(_paths.PROTO, "paper_data"); meta = json.load(open(os.path.join(P, "meta.json")))
    for k, m in meta.items():
        S[k] = ([float(r["score"]) for r in csv.DictReader(open(os.path.join(P, k + ".csv"), encoding="utf-8"))], len(m["labels"]), m["U"], m["L"])
    S["WGP139"] = ([float(r["score"]) for r in csv.DictReader(open("data/wgp_manual.csv", encoding="utf-8"))], 8, 100, 0)
    S["table3"] = ([82,80,76,75,72,70,69,69,68,68,67,65,65,62,61,59,58,57,57,57,56,56,55,54,53,52,52,51,50,50], 5, 100, 0)
    for f in sorted(os.listdir("data")):
        if f.startswith("tc"): S[f[:-4]] = ([float(r["score"]) for r in csv.DictReader(open(os.path.join("data", f)))], 5, 100, 0)
    return S

if __name__ == "__main__":
    modes = ("plain", "justified", "strict", "patched"); f = lambda p: "none" if p is None else f"N={p[0]} {p[1]:.3f}"
    print(f"{'data':<17}{'n':>4}{'|L|':>4} | " + " | ".join(f"{m:>10}" for m in ("free", "θ<=Θ", "θ=Θ", "patched")))
    for name, (v, K, U, L) in datasets().items():
        out = [pick(v, K, U, L, m) for m in modes]
        print(f"{name:<17}{len(v):>4}{K:>4} | " + " | ".join(f"{f(p):>10}" for p in out) + f" | sizes(θ<=Θ)={out[1][2] if out[1] else None}")
    if "--robust" in sys.argv:
        rng = np.random.default_rng(42)
        def gen(kind, n):
            if kind == "normal": x = rng.normal(62, 13, n)
            elif kind == "skew": x = 95 - rng.gamma(2.2, 9, n)
            elif kind == "bimodal": x = np.concatenate([rng.normal(45, 7, n // 2), rng.normal(75, 7, n - n // 2)])
            elif kind == "outlier": x = np.concatenate([rng.normal(60, 9, n - 2), [97, 18]])
            else: x = rng.uniform(30, 95, n)
            return np.clip(np.round(x), 1, 99)
        tot = 0; st = dict(same_as_strict=0, none=0, zero=0, fewer_than_3=0, free_fewer_than_3=0, all_grades=0)
        for kind in ("normal", "skew", "bimodal", "outlier", "uniform"):
            for n in (30, 60, 120):
                for K in (5, 8):
                    for rep in range(6):
                        v = gen(kind, n); tot += 1
                        j = pick(v, K, 100, 0, "justified"); s = pick(v, K, 100, 0, "strict"); fr = pick(v, K, 100, 0, "plain")
                        st["free_fewer_than_3"] += fr[0] < 3
                        if j is None: st["none"] += 1; continue
                        st["zero"] += j[1] < 1e-12; st["fewer_than_3"] += j[0] < 3; st["all_grades"] += j[0] == K
                        st["same_as_strict"] += s is not None and s[3] == j[3]
        print(f"\n{tot} synthetic class-like datasets, rule θ<=Θ:"); [print(f"  {k:<18}{v:>4}") for k, v in st.items()]
