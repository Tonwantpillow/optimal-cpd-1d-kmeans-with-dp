"""Section 7 of docs/analysis/13 (cost). The package is instrumented in memory only.

For `grade` on several inputs: time inside `_fill_layers`, time inside `_summarise_tied`,
number of calls of each, number of table cells, number of (m, b, a) transitions actually executed
(the n'^2 N factor of the bound), and the number of group_withinss evaluations made by the tie
pass (one per tight edge it walks).

  python t_cost.py
"""
import csv
import json
import os
import random
import sys
import time

sys.path.insert(0, os.environ["REVIEW_REPO"])
import omega_ckmeans._search as S                      # noqa: E402
from omega_ckmeans import grade                        # noqa: E402

REPO = os.environ["REVIEW_REPO"]
stat = {}
_fill, _summ = S._fill_layers, S._summarise_tied


def fill(u, k, n_sd, n_c, *rest):
    # rest is (rng,) up to version 2 of the search, (reach_sd, rng) from version 3.
    t = time.perf_counter()
    _fill(u, k, n_sd, n_c, *rest)
    stat["fill_s"] += time.perf_counter() - t
    stat["fills"] += 1
    n = len(u)
    stat["cells"] += k * (n + 1) * (n_sd + 1) * (n_c + 1) * 2
    # bound of section 7 for this range: N * n'^2 * S * C
    stat["bound"] += k * n * n * (n_sd + 1) * (n_c + 1)


class CountingProblem:
    """Wraps Problem to count group_withinss calls made during the tie pass."""

    def __init__(self, p):
        self._p = p

    def __getattr__(self, name):
        return getattr(self._p, name)

    def group_withinss(self, a, b):
        stat["tie_edges"] += 1
        return self._p.group_withinss(a, b)


def summ(problem, rng, k, s, c, *memo):
    t = time.perf_counter()
    out = _summ(CountingProblem(problem), rng, k, s, c, *memo)
    stat["summ_s"] += time.perf_counter() - t
    stat["summ_calls"] += 1
    return out


S._fill_layers, S._summarise_tied = fill, summ


def run(name, scores, n_labels, U, L):
    stat.clear()
    stat.update(fill_s=0.0, summ_s=0.0, fills=0, cells=0, bound=0, tie_edges=0, summ_calls=0)
    t = time.perf_counter()
    r = grade(scores, [f"G{i}" for i in range(n_labels)], U, L)
    total = time.perf_counter() - t
    print(f"{name:28} n'={r.n_distinct:4} |L|={n_labels:2} N={r.N:2} n_tied={r.n_tied:<8} total {total:7.2f}s  "
          f"fill {stat['fill_s']:7.2f}s ({stat['fills']} ranges)  tie pass {stat['summ_s']:7.2f}s "
          f"({stat['summ_calls']} calls, {stat['tie_edges']:,} edges)  cells {stat['cells']:,}  "
          f"sum of N n'^2 S C {stat['bound']:,}")
    return total, dict(stat)


if __name__ == "__main__":
    rows = list(csv.DictReader(open(os.path.join(REPO, "data", "wgp_manual.csv"), encoding="utf-8")))
    real = [float(r["score"]) for r in rows]
    run("real data (139 scores)", real, 8, 100, 0)
    meta = json.load(open(os.path.join(REPO, "data", "cpd_paper", "meta.json"), encoding="utf-8"))
    for name, m in meta.items():
        rows = list(csv.DictReader(open(os.path.join(REPO, "data", "cpd_paper", name + ".csv"), encoding="utf-8")))
        run(name, [float(r["score"]) for r in rows], len(m["labels"]), m["U"], m["L"])
    run("equal gaps, 21 values", list(range(0, 101, 5)), 13, 100, 0)
    run("equal gaps, 28 values", list(range(0, 82, 3)), 14, 100, 0)
    run("equal gaps, 41 values", [x * 2.5 for x in range(41)], 14, 100, 0)
    run("equal gaps, 51 values", list(range(0, 101, 2)), 14, 100, 0)
    run("every integer 0..100", list(range(0, 101)), 8, 100, 0)
    rng = random.Random(2)
    # resolution: the same class at 0, 1 and 2 decimals (S grows with the resolution)
    base = [min(100.0, max(0.0, rng.gauss(62, 14))) for _ in range(60)]
    for d in (0, 1, 2):
        run(f"60 normal scores, {d} decimals", [round(x, d) for x in base], 8, 100, 0)
