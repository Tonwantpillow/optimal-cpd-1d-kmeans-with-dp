"""Pilot runs behind docs/analysis/11 (design of the experiments for the article).
Run from the repository root:  python docs/analysis/proto/pilot_experiment_design.py <part>
  gap                       printed / manual results against the best Ω′ at the same number of grades,
                            with and without the outer rule θ <= Θ; our complete rule on the same data
  rerun                     the paper's three methods re-written without randomness: same partition as printed?
                            and the paper's loop re-run to its end, with M-CPD (the best of the three)
  ckmeans                   original Ckmeans (lowest withinss) against the Ω′-optimal partition for each k
  bounds                    real data: dependence on the declared highest / lowest possible score, and on rounding
  stability <data> <trials> one student's score moved by one step: how many other students change group
                            <data> is one of EMP1 EMP2 STD1 STD2 real139

The re-written methods are stand-ins, not the paper's tool: widest gaps (ties: most uniform widths, as the
paper states), exact 1-D k-means (Ckmeans) and exact 1-D k-medoids inside the paper's loop
"j = 0, then while j <= Θ; return the j with the highest Ω′".
"""
import _paths, csv, itertools, json, os, random, statistics, sys, time
import numpy as np
import omega_ckmeans as K
from optimal_cpd_omega_prime import ckmeans_1d_dp

GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]


def cuts_of(labels):
    return tuple(i for i in range(1, len(labels)) if labels[i] != labels[i - 1])


def datasets():
    folder = os.path.join(_paths.PROTO, "paper_data"); out = {}
    meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))
    for name, m in meta.items():
        rows = list(csv.DictReader(open(os.path.join(folder, name + ".csv"), encoding="utf-8")))
        out[name] = dict(scores=[float(r["score"]) for r in rows], labels=m["labels"], U=m["U"], L=m["L"],
                         methods={meth: cuts_of([r[meth] for r in rows]) for meth in m["reported"]})
    rows = list(csv.DictReader(open(os.path.join("data", "wgp_manual.csv"), encoding="utf-8")))
    out["real139"] = dict(scores=[float(r["score"]) for r in rows], labels=GRADES8, U=100, L=0,
                          methods={"manual": cuts_of([r["grade_iter2"] for r in rows])})
    out["table3"] = dict(scores=TABLE3, labels=list("ABCDF"), U=100, L=0, methods={"A1": (2, 4, 13), "A2": (4, 13)})
    return out


def desc(v):
    return sorted(v, reverse=True)


def sizes_of(v, cuts):
    return np.diff([0, *cuts, len(v)]).tolist()


def sse_cuts(v, k):
    """Exact 1-D k-means (lowest withinss); cuts in the descending order."""
    asc = sorted(v); n = len(asc); starts = ckmeans_1d_dp(np.array(asc, float), k)
    sizes = [b - a for a, b in zip(starts, starts[1:] + [n])][::-1]
    return tuple(int(x) for x in np.cumsum(sizes)[:-1])


def l1_cuts(v, k):
    """Exact 1-D k-medoids (lowest sum of absolute deviations from the group median); cuts in the descending order."""
    x = sorted(v); n = len(x); pre = [0.0]
    for t in x:
        pre.append(pre[-1] + t)

    def cost(a, b):                                   # x[a..b] inclusive
        m = (a + b) // 2; med = x[m]
        return med * (m - a + 1) - (pre[m + 1] - pre[a]) + (pre[b + 1] - pre[m + 1]) - med * (b - m)
    inf = float("inf"); D = [[inf] * (n + 1) for _ in range(k + 1)]; B = [[0] * (n + 1) for _ in range(k + 1)]; D[0][0] = 0
    for m in range(1, k + 1):
        for i in range(m, n + 1):
            for j in range(m, i + 1):
                if D[m - 1][j - 1] == inf:
                    continue
                c = D[m - 1][j - 1] + cost(j - 1, i - 1)
                if c < D[m][i] - 1e-12:
                    D[m][i] = c; B[m][i] = j - 1
    starts = []; i = n
    for m in range(k, 0, -1):
        s = B[m][i]; starts.append(s); i = s
    starts = sorted(starts); sizes = [b - a for a, b in zip(starts, starts[1:] + [n])][::-1]
    return tuple(int(t) for t in np.cumsum(sizes)[:-1])


def wgf_cuts(v, k):
    """Cut at the k-1 widest gaps; among equally wide candidates take the set with the most uniform group widths."""
    d = desc(v); gaps = [(d[i - 1] - d[i], i) for i in range(1, len(d))]
    if k == 1:
        return ()
    threshold = sorted(gaps, key=lambda t: -t[0])[k - 2][0]
    sure = [i for g, i in gaps if g > threshold + 1e-12]; tied = [i for g, i in gaps if abs(g - threshold) <= 1e-12]
    best = None
    for combo in itertools.combinations(tied, k - 1 - len(sure)):
        cuts = tuple(sorted(sure + list(combo))); b = [0, *cuts, len(d)]
        w = [d[a] - d[e - 1] for a, e in zip(b[:-1], b[1:])]; s = statistics.stdev(w) if len(w) > 1 else 0
        if best is None or s < best[0] - 1e-12:
            best = (s, cuts)
    return best[1]


def paper_loop(v, labels, U, L, partition):
    """Algorithms 1-3 of the CPD paper with a given partitioner."""
    n_lab = len(labels); results = []
    e = K.evaluate_partition(v, partition(v, min(n_lab, len(set(v)))), n_lab, U, L); results.append(e); Theta = e.Theta; j = 1
    while j <= Theta and n_lab - j >= 1:
        e = K.evaluate_partition(v, partition(v, n_lab - j), n_lab, U, L); results.append(e); Theta = e.Theta; j += 1
    return max(results, key=lambda r: r.omega_prime), results


PARTITIONERS = (("WGF", wgf_cuts), ("K-CPD (exact k-means)", sse_cuts), ("PAM-CPD (exact k-medoids)", l1_cuts))


def part_gap(D):
    print("printed / manual result | best Ω′ at the same N without the outer rule | with θ <= Θ")
    for name, d in D.items():
        v, nl, U, L = d["scores"], len(d["labels"]), d["U"], d["L"]
        for m, cuts in d["methods"].items():
            e = K.evaluate_partition(v, cuts, nl, U, L); a = K.optimal_partition(v, e.N, nl, U, L)
            b = K.optimal_partition(v, e.N, nl, U, L, require_theta_le_Theta=True)
            top = a.evaluation
            share = e.omega_prime / top.omega_prime if top.omega_prime > 0 else float("nan")
            equal = any(desc(v)[c - 1] == desc(v)[c] for c in cuts)
            print(f"  {name:8} {m:8} N={e.N} θ={e.theta} Θ={e.Theta} allowed={e.theta_le_Theta!s:5} Ω′={e.omega_prime:.4f} | "
                  f"{top.omega_prime:.4f} (share {share:.2f}; θ={top.theta} Θ={top.Theta} allowed={top.theta_le_Theta}; sizes {sizes_of(v, a.cuts)}) | "
                  f"{'none' if b is None else f'{b.evaluation.omega_prime:.4f}'}{'  separates equal scores' if equal else ''}")
    print("our complete rule")
    for name, d in D.items():
        r = K.grade(d["scores"], d["labels"], d["U"], d["L"]); s = sizes_of(d["scores"], r.cuts)
        print(f"  {name:8} N={r.N} Ω′={r.evaluation.omega_prime:.4f} sizes={s} groups with at most 2 people={sum(x <= 2 for x in s)} tied={r.n_tied}")


def part_rerun(D):
    print("same N as printed: is the re-written partition identical to the printed one?")
    same = total = 0
    for name, d in D.items():
        if name in ("real139", "table3"):
            continue
        v = d["scores"]
        for m, cuts in d["methods"].items():
            if m.lower().startswith("z"):
                continue
            N = len(cuts) + 1; own = {"WGF-CPD": wgf_cuts, "K-CPD": sse_cuts, "PAM-CPD": l1_cuts}[m](v, N)
            alt = {label: f(v, N) for label, f in PARTITIONERS}
            total += 1; same += tuple(own) == tuple(cuts)
            print(f"  {name:5} {m:8} N={N}: printed {cuts} | re-written {tuple(own)} | {'identical' if tuple(own) == tuple(cuts) else 'DIFFERENT'}"
                  f" | k-means squares = k-medoids: {alt['K-CPD (exact k-means)'] == alt['PAM-CPD (exact k-medoids)']}")
    print(f"  identical: {same} of {total}")
    print("the paper's loop run to its end (N, Ω′), and M-CPD = the best of the three")
    for name, d in D.items():
        v, lab, U, L = d["scores"], d["labels"], d["U"], d["L"]; row = []; best_rerun = 0
        for label, f in PARTITIONERS:
            best, res = paper_loop(v, lab, U, L, f); best_rerun = max(best_rerun, best.omega_prime)
            row.append(f"{label}: N={best.N} {best.omega_prime:.4f} tried N={[r.N for r in res]}")
        printed = {m: K.evaluate_partition(v, c, len(lab), U, L).omega_prime for m, c in d["methods"].items() if not m.lower().startswith("z")}
        ours = K.grade(v, lab, U, L).evaluation.omega_prime
        print(f"  {name:8} " + " | ".join(row))
        print(f"           M-CPD re-written {best_rerun:.4f}; best printed/manual {max(printed.values()):.4f}; ours {ours:.4f}")


def part_ckmeans(D):
    for name, d in D.items():
        v, lab, U, L = d["scores"], d["labels"], d["U"], d["L"]; rows = []
        for k in range(2, min(len(lab), len(set(v))) + 1):
            c = sse_cuts(v, k); e = K.evaluate_partition(v, c, len(lab), U, L); o = K.optimal_partition(v, k, len(lab), U, L)
            rows.append(f"k={k}: {e.omega_prime:.3f} / {o.evaluation.omega_prime:.3f}")
        print(f"  {name:8} Ω′ of the withinss-optimal partition / best Ω′:  " + "  ".join(rows))


def part_bounds(D):
    d = D["real139"]; v = d["scores"]
    for U, L in ((100, 0), (100, 10), (100, 20), (100, 30), (100, 35), (99.1, 0), (110, 0)):
        r = K.grade(v, d["labels"], U, L)
        print(f"  U={U:<5} L={L:<3}: N={r.N} Ω′={r.evaluation.omega_prime:.4f} grades={' '.join(r.group_labels)} sizes={sizes_of(v, r.cuts)}")
    w = [round(x) for x in v]; t = time.time(); r = K.grade(w, d["labels"], 100, 0); sec = time.time() - t
    t = time.time(); r0 = K.grade(v, d["labels"], 100, 0); sec0 = time.time() - t
    same = sum(a == b for a, b in zip(r0.score_labels, r.score_labels))
    print(f"  rounded to whole numbers: N={r.N} Ω′={r.evaluation.omega_prime:.4f} sizes={sizes_of(w, r.cuts)} time {sec:.1f}s (full resolution {sec0:.1f}s); "
          f"students with the same grade as at full resolution: {same} of {len(v)}")


def part_stability(D, name, trials):
    d = D[name]; v = list(d["scores"]); lab = d["labels"]; U, L = d["U"], d["L"]
    step = {"real139": 1.0, "EMP1": 0.05, "EMP2": 1, "STD1": 0.04, "STD2": 1}[name]

    def ranks(scores, cuts):
        order = sorted(range(len(scores)), key=lambda i: -scores[i]); b = [0, *cuts, len(scores)]; out = [0] * len(scores)
        for g, (a, e) in enumerate(zip(b[:-1], b[1:])):
            for p in range(a, e):
                out[order[p]] = g
        return out
    methods = {"ours": lambda s: K.grade(s, lab, U, L).cuts}
    for label, f in PARTITIONERS:
        methods[label + " loop"] = (lambda s, f=f: paper_loop(s, lab, U, L, f)[0].cuts)
    base = {m: f(v) for m, f in methods.items()}; base_rank = {m: ranks(v, c) for m, c in base.items()}
    rng = random.Random(11); moved = {m: [] for m in methods}; n_changed = {m: 0 for m in methods}; t0 = time.time()
    for _ in range(trials):
        i = rng.randrange(len(v)); s = v[:]; s[i] = round(min(U, max(L, s[i] + rng.choice([-step, step]))), 2)
        for m, f in methods.items():
            c = f(s); r = ranks(s, c); n_changed[m] += len(c) != len(base[m])
            moved[m].append(sum(1 for j in range(len(v)) if j != i and r[j] != base_rank[m][j]))
    print(f"  {name}: one student's score moved by {step}, {trials} trials [{time.time() - t0:.0f}s]")
    for m in methods:
        a = sorted(moved[m])
        print(f"    {m:32} N={len(base[m]) + 1}: number of grades changed in {n_changed[m]} trials; other students who changed group: "
              f"mean {sum(a) / len(a):.1f}, most {a[-1]}; nobody else changed in {sum(x == 0 for x in a)} trials")


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else ""
    D = datasets()
    if part == "gap": part_gap(D)
    elif part == "rerun": part_rerun(D)
    elif part == "ckmeans": part_ckmeans(D)
    elif part == "bounds": part_bounds(D)
    elif part == "stability": part_stability(D, sys.argv[2], int(sys.argv[3]))
    else: print(__doc__)
