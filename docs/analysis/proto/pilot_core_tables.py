"""Pilot numbers behind docs/analysis/12 (plan of the core tables of the article).
Run from the repository root:  python docs/analysis/proto/pilot_core_tables.py <part>
  count     how many partitions a search that tries everything would evaluate (equal scores kept together,
            every number of groups from 1 to the number of labels), against the time of `grade` and of M-CPD
  scale     time of `grade` on generated class-like scores: students x score resolution x number of labels
  kmeans    lowest withinss found by the re-written K-CPD partitioner against the package `kmeans1d`
            (needs:  pip install kmeans1d  -- used for this check only, not a dependency of the project)
  data      fingerprints of the generated datasets (the 810 class-like datasets and the 24 of `scale`):
            equal fingerprints on two machines mean the two machines generate the same scores

On Windows run with  python -X utf8 ...  : the output contains characters outside the console code page.
"""
import _paths, hashlib, math, random, statistics, sys, time
from fractions import Fraction

import omega_ckmeans as K
from omega_ckmeans._grid import build_grid
from omega_ckmeans._search import Problem
import baselines_proto as B
from pilot_experiment_design import GRADES8, datasets


def n_partitions(n_distinct, num_labels):
    return sum(math.comb(n_distinct - 1, k - 1) for k in range(1, min(num_labels, n_distinct) + 1))


def timed(f, repeat=3):
    best = None
    for _ in range(repeat):
        t = time.perf_counter(); out = f(); dt = time.perf_counter() - t
        best = dt if best is None else min(best, dt)
    return out, best


def generated(n, decimals, seed):
    rng = random.Random(seed)
    return [min(100.0, max(0.0, round(rng.gauss(65, 12), decimals))) for _ in range(n)]


def part_count():
    print("data      n   n'  |L|   partitions to try      grade (s)   M-CPD re-written (s)")
    for name, d in datasets().items():
        v, labels, U, L = d["scores"], d["labels"], d["U"], d["L"]
        n_distinct = len(set(v))
        r, t_ours = timed(lambda: K.grade(v, labels, U, L))
        _, t_m = timed(lambda: B.m_cpd(v, len(labels), U, L))
        print(f"{name:8} {len(v):3} {n_distinct:4} {len(labels):4} {n_partitions(n_distinct, len(labels)):>19,} "
              f"{t_ours:13.3f} {t_m:13.3f}   N={r.N} Ω′={r.evaluation.omega_prime:.4f} tied={r.n_tied}")


def part_scale():
    print("students  decimals  |L|   n' (3 seeds)        grade seconds (3 seeds)      median")
    for decimals in (0, 1):
        for n in (50, 100, 200, 400):
            for labels in (list("ABCDF"), GRADES8):
                nd, ts = [], []
                for seed in (1, 2, 3):
                    v = generated(n, decimals, seed); nd.append(len(set(v)))
                    _, t = timed(lambda: K.grade(v, labels, 100, 0), repeat=1); ts.append(t)
                print(f"{n:8} {decimals:9} {len(labels):4}   {str(nd):18} {str([round(t, 2) for t in ts]):28} "
                      f"{statistics.median(ts):6.2f}", flush=True)


def part_kmeans():
    import kmeans1d

    def wss_groups(groups):
        return sum((sum(x * x for x in g) - Fraction(sum(g) ** 2, len(g)) for g in groups), Fraction(0))
    cases = bad = 0
    for name, d in datasets().items():
        p = Problem(build_grid(d["scores"], d["U"], d["L"])); xs = list(p.grid.xs)
        for k in range(1, min(p.n, len(d["labels"])) + 1):
            b = [0, *B.kmeans_cuts(p, k), len(xs)]
            own = wss_groups([xs[a:e] for a, e in zip(b[:-1], b[1:])])
            found, _ = kmeans1d.cluster(xs, k); by = {}
            for x, c in zip(xs, found):
                by.setdefault(c, []).append(x)
            cases += 1; bad += own != wss_groups(list(by.values()))
    print(f"lowest withinss, re-written K-CPD partitioner against kmeans1d: {cases} (dataset, k) cases, different {bad}")


def part_data():
    from audit_tie_and_letters import suite
    for name in ("int", "int12", "dec1"):
        h = hashlib.sha256(); count = 0
        for seed, size, kind, num_labels, v in suite(name):
            h.update((f"{seed}|{size}|{kind}|{num_labels}|" + ",".join(f"{float(x):.4f}" for x in v) + "\n").encode())
            count += 1
        print(f"{name:6} {count:4} datasets  {h.hexdigest()[:16]}")
    h = hashlib.sha256()
    for decimals in (0, 1):
        for n in (50, 100, 200, 400):
            for seed in (1, 2, 3):
                h.update((f"{decimals}|{n}|{seed}|" + ",".join(f"{x:.1f}" for x in generated(n, decimals, seed)) + "\n").encode())
    print(f"scale    24 datasets  {h.hexdigest()[:16]}")


if __name__ == "__main__":
    {"count": part_count, "scale": part_scale, "kmeans": part_kmeans, "data": part_data}[sys.argv[1]]()
