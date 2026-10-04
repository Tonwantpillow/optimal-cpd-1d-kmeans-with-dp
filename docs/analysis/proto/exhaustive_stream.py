"""The complete rule by trying every partition, without keeping the partitions in memory.
Run from the repository root:  python docs/analysis/proto/exhaustive_stream.py <data> [processes]
  <data> is one of EMP1 EMP2 STD1 STD2 table3

Uses the functions of tests/exhaustive.py (to_grid, omega, withinss) and the same ordering key; only the best
partition and the number of partitions tied with it on (Ω′, Ω3) are kept. tests/exhaustive.best_overall keeps
every partition and needs several GB for STD1 (27,840,518 partitions).

On Windows run with  python -X utf8 ...  : the output contains characters outside the console code page.
"""
import _paths, os, sys, time
from itertools import combinations
from multiprocessing import Pool

sys.path.insert(0, os.path.join(_paths.ROOT, "tests"))
import exhaustive as X
import omega_ckmeans as K
from pilot_experiment_design import datasets

_job = {}


def _init(scores, num_labels, U, L):
    xs, upper, lower = X.to_grid(scores, U, L)
    _job.update(xs=xs, upper=upper, lower=lower, num_labels=num_labels,
                allowed=[c for c in range(1, len(xs)) if xs[c - 1] != xs[c]])


def _chunk(task):
    """All partitions into n_groups groups whose first cut is allowed[first] (first is None: no cut at all)."""
    n_groups, first = task
    xs, allowed, nl, upper, lower = _job["xs"], _job["allowed"], _job["num_labels"], _job["upper"], _job["lower"]
    if first is None:
        todo = [()]
    else:
        head = allowed[first]
        todo = ((head, *rest) for rest in combinations(allowed[first + 1:], n_groups - 2))
    best = None; tied = 0; seen = 0
    for cuts in todo:
        seen += 1
        o1, o2, o3, theta, Theta = X.omega(xs, cuts, nl, upper, lower)
        if theta > Theta:
            continue
        top = (round(o1 * o2 * o3, 12), round(o3, 12))
        if best is not None and top < best[0][0]:
            continue
        key = (top, -X.withinss(xs, cuts), cuts)
        if best is None or top > best[0][0]:
            best = (key, cuts, o1 * o2 * o3); tied = 1
        else:
            tied += 1
            if key > best[0]:
                best = (key, cuts, o1 * o2 * o3)
    return best, tied, seen


if __name__ == "__main__":
    name = sys.argv[1]; procs = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    d = datasets()[name]; v, labels, U, L = d["scores"], d["labels"], d["U"], d["L"]
    _init(v, len(labels), U, L); n_allowed = len(_job["allowed"])
    tasks = []
    for n_groups in range(1, min(len(labels), len(set(v))) + 1):
        tasks += [(n_groups, None)] if n_groups == 1 else [(n_groups, f) for f in range(n_allowed - (n_groups - 2))]
    t = time.time(); best = None; tied = 0; seen = 0
    with Pool(procs, initializer=_init, initargs=(v, len(labels), U, L)) as pool:
        for b, n_tied, n_seen in pool.imap_unordered(_chunk, tasks):
            seen += n_seen
            if b is None:
                continue
            if best is None or b[0][0] > best[0][0]:
                best, tied = b, n_tied
            elif b[0][0] == best[0][0]:
                tied += n_tied
                if b[0] > best[0]:
                    best = b
    dt = time.time() - t
    r = K.grade(v, labels, U, L)
    same = tuple(best[1]) == tuple(r.cuts) and abs(best[2] - r.evaluation.omega_prime) < 1e-12 and tied == r.n_tied
    print(f"{name}: tried {seen:,} partitions in {dt:.0f}s ({seen / dt:,.0f}/s with {procs} process(es))")
    print(f"  trying everything: N={len(best[1]) + 1} cuts={tuple(best[1])} Ω′={best[2]:.6f} tied={tied}")
    print(f"  package          : N={r.N} cuts={tuple(r.cuts)} Ω′={r.evaluation.omega_prime:.6f} tied={r.n_tied}")
    print(f"  same = {same}", flush=True)
