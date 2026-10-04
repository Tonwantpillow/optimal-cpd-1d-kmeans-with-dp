"""Pilot runs behind docs/analysis/15 (plan of the extension tier: stability, bounds, large classes).
Run from the repository root:  python -X utf8 docs/analysis/proto/pilot_extension.py <part>
  stability <data> [processes]   every student in turn, score moved up and down by one step: how many OTHER
                                 students get a different grade; for our rule and the re-written methods.
                                 <data> is one of EMP1 EMP2 STD1 STD2 real139 table3
  bounds                         the declared highest / lowest possible score replaced by the highest / lowest
                                 score in the data: number of grades, Ω′, students whose grade changes
  large <students> <decimals>    one generated class of that size: distinct scores, time and peak memory of `grade`
                                 (run each size in a process of its own; the peak is that of the process)

The step is 1% of (U - L), but never less than the resolution of the scores.
Grades of the re-written methods are placed with the project's rule (place_labels); when a result leaves more
grades unused than it has qualifying gaps (θ > Θ) the groups take the grades from the top, and this is counted.
"""
import _paths, random, statistics, sys, time
from multiprocessing import Pool

import omega_ckmeans as K
from omega_ckmeans._grid import build_grid
import baselines_proto as B
from pilot_experiment_design import GRADES8, datasets

METHODS = ("ours", "WGF-CPD", "K-CPD", "PAM-CPD", "M-CPD")


def letters_of(scores, cuts, labels, U, L):
    """(grade of every student in input order, number of groups, True when the grades had to be taken from the top)."""
    placed = K.place_labels(scores, cuts, labels, U, L); fallback = placed is None
    if fallback:
        placed = labels[:len(cuts) + 1]
    order = sorted(range(len(scores)), key=lambda i: -scores[i]); bounds = [0, *cuts, len(scores)]; out = [None] * len(scores)
    for label, a, b in zip(placed, bounds[:-1], bounds[1:]):
        for position in range(a, b):
            out[order[position]] = label
    return out, len(cuts) + 1, fallback


def all_methods(scores, labels, U, L):
    """{method: (grades in input order, N, Ω′, fallback)}"""
    r = K.grade(scores, labels, U, L)
    out = {"ours": (list(r.score_labels), r.N, r.evaluation.omega_prime, False)}
    winner, best, results = B.m_cpd(scores, len(labels), U, L)
    for name, e in results.items():
        out[name] = (*letters_of(scores, e.cuts, labels, U, L)[:2], e.omega_prime, letters_of(scores, e.cuts, labels, U, L)[2])
    out["M-CPD"] = out[winner]
    return out


def step_of(scores, U, L):
    unit = 10.0 ** -build_grid(scores, U, L).decimals
    return max(unit, round((U - L) / 100 / unit) * unit)


_job = {}


def _init(scores, labels, U, L, step, digits):
    _job.update(scores=scores, labels=labels, U=U, L=L, step=step, digits=digits, base=all_methods(scores, labels, U, L))


def _trial(task):
    i, sign = task; j = _job; s = list(j["scores"])
    s[i] = round(min(j["U"], max(j["L"], s[i] + sign * j["step"])), j["digits"])
    if s[i] == j["scores"][i]:
        return None
    now = all_methods(s, j["labels"], j["U"], j["L"]); out = {}
    for m in METHODS:
        base = j["base"][m]
        others = sum(1 for p in range(len(s)) if p != i and now[m][0][p] != base[0][p])
        out[m] = (others, now[m][1] != base[1], now[m][3])
    return out


def part_stability(name, procs):
    d = datasets()[name]; v, labels, U, L = list(d["scores"]), d["labels"], d["U"], d["L"]
    step = step_of(v, U, L); digits = build_grid(v, U, L).decimals + 2; t = time.time()
    tasks = [(i, sign) for i in range(len(v)) for sign in (+1, -1)]
    with Pool(procs, initializer=_init, initargs=(v, labels, U, L, step, digits)) as pool:
        results = [r for r in pool.map(_trial, tasks, chunksize=4) if r is not None]
    print(f"{name}: {len(v)} students, step {step:g}, {len(results)} trials [{time.time() - t:.0f}s]")
    print("  method     others whose grade changed: mean  median  most   trials with none   trials where N changed   grades from the top")
    for m in METHODS:
        a = sorted(r[m][0] for r in results)
        print(f"  {m:9} {statistics.mean(a):32.2f} {statistics.median(a):7.1f} {a[-1]:5} {sum(x == 0 for x in a):12} "
              f"({100 * sum(x == 0 for x in a) / len(a):5.1f}%) {sum(r[m][1] for r in results):14} {sum(r[m][2] for r in results):22}", flush=True)


def part_bounds():
    print("data      U       L       method   N   Ω′       students with a different grade than under the declared U and L")
    for name, d in datasets().items():
        v, labels, U, L = list(d["scores"]), d["labels"], d["U"], d["L"]
        base = all_methods(v, labels, U, L)
        for U2, L2 in ((U, L), (max(v), L), (U, min(v)), (max(v), min(v))):
            now = all_methods(v, labels, U2, L2)
            for m in ("ours", "M-CPD"):
                changed = sum(a != b for a, b in zip(now[m][0], base[m][0]))
                print(f"{name:8} {U2:7g} {L2:7g}  {m:6} {now[m][1]:3}   {now[m][2]:.4f}   {changed:4} of {len(v)}", flush=True)


def part_large(n, decimals):
    import resource
    rng = random.Random(1)
    v = [min(100.0, max(0.0, round(rng.gauss(65, 15), decimals))) for _ in range(n)]
    t = time.time(); r = K.grade(v, GRADES8, 100, 0); dt = time.time() - t
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(f"students {n:5}  decimals {decimals}  distinct {len(set(v)):5}  N={r.N}  Ω′={r.evaluation.omega_prime:.4f}  "
          f"tied={r.n_tied}  {dt:8.1f}s  peak {peak:7.0f} MB", flush=True)


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "stability":
        part_stability(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif part == "bounds":
        part_bounds()
    elif part == "large":
        part_large(int(sys.argv[2]), int(sys.argv[3]))
