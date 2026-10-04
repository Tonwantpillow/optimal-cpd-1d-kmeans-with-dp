"""Step 5 of docs/analysis/09: the package against the prototype it was built from.

Run from the repository root:

    python scripts/check_against_prototype.py            both parts
    python scripts/check_against_prototype.py compare    grade() on the 810 class-like datasets
    python scripts/check_against_prototype.py measure    run time and peak memory on 6 datasets

compare : N, cuts and the grade of each group must be identical on every dataset
          of suite("int"), suite("int12") and suite("dec1") of
          docs/analysis/proto/audit_tie_and_letters.py.
measure : the package may take at most 1.5 times as long as the prototype on
          each dataset. Every measurement runs in a process of its own, so the
          peak memory is that of one run only. Each implementation is run twice,
          alternating, and the faster run counts.

The exit status is 0 when every criterion holds.
"""

import csv
import json
import os
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "docs", "analysis", "proto"))
os.chdir(ROOT)

import omega_dp_proto as prototype                      # noqa: E402
from audit_tie_and_letters import suite                 # noqa: E402

import omega_ckmeans                                    # noqa: E402

GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
MAX_TIME_RATIO = 1.5
# Single runs on a busy machine vary by tens of percent; each implementation is
# run this many times, alternating, and its fastest run is the one compared.
REPEATS = 2


def labels_for(num_labels):
    if num_labels == 8:
        return GRADES8
    if num_labels == 5:
        return ["A", "B", "C", "D", "F"]
    return [f"G{i}" for i in range(1, num_labels + 1)]


# --------------------------------------------------------------------------
# compare
# --------------------------------------------------------------------------

def compare():
    total = different = 0
    start = time.perf_counter()
    for name in ("int", "int12", "dec1"):
        count = bad = 0
        for seed, n, kind, num_labels, scores in suite(name):
            labels = labels_for(num_labels)
            old = prototype.grade(scores, labels, 100, 0)
            new = omega_ckmeans.grade(scores, labels, 100, 0)
            count += 1
            if old is None or new.status != "ok":
                same = old is None and new.status != "ok"
            else:
                same = (old["N"] == new.N and tuple(old["cuts"]) == new.cuts
                        and list(old["grades_used"]) == list(new.group_labels))
            if not same:
                bad += 1
                print(f"  DIFFERENT: {name} seed={seed} n={n} {kind} |L|={num_labels}")
        print(f"{name:<6} {count:>4} datasets, {bad} different "
              f"[{time.perf_counter() - start:.0f}s]", flush=True)
        total += count
        different += bad
    print(f"compare: {total} datasets, {different} different")
    return total == 810 and different == 0


# --------------------------------------------------------------------------
# measure
# --------------------------------------------------------------------------

def synthetic(n, decimals):
    rng = np.random.default_rng(7)
    return np.clip(np.round(rng.normal(62, 13, n), decimals), 1, 99)


def real_scores():
    with open(os.path.join("data", "wgp_manual.csv"), encoding="utf-8") as f:
        return [float(row["score"]) for row in csv.DictReader(f)]


DATASETS = {
    "real 139 scores (2 decimals)": real_scores,
    "300 people, whole numbers": lambda: synthetic(300, 0),
    "2000 people, whole numbers": lambda: synthetic(2000, 0),
    "300 people, 1 decimal": lambda: synthetic(300, 1),
    "300 people, 2 decimals": lambda: synthetic(300, 2),
    "600 people, 2 decimals": lambda: synthetic(600, 2),
}


def peak_memory_mb():
    """Peak resident memory of this process."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (field, ctypes.c_size_t) for field in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

        kernel32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters),
                                               wintypes.DWORD]
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters),
                                   counters.cb)
        return counters.PeakWorkingSetSize / 2 ** 20
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2 ** 20 if sys.platform == "darwin" else peak / 1024


def run_one(which, dataset):
    """Child process: one implementation on one dataset; prints one JSON line."""
    scores = DATASETS[dataset]()
    start = time.perf_counter()
    if which == "prototype":
        r = prototype.grade(scores, GRADES8, 100, 0)
        answer = [r["N"], list(r["cuts"]), list(r["grades_used"])]
    else:
        r = omega_ckmeans.grade(scores, GRADES8, 100, 0)
        answer = [r.N, list(r.cuts), list(r.group_labels)]
    seconds = time.perf_counter() - start
    print(json.dumps(dict(seconds=seconds, peak_mb=peak_memory_mb(), answer=answer)))


def measure():
    ok = True
    rows = []
    for dataset in DATASETS:
        result = {}
        for _ in range(REPEATS):                    # alternate, keep the fastest run of each
            for which in ("prototype", "package"):
                child = subprocess.run([sys.executable, __file__, "_one", which, dataset],
                                       capture_output=True, text=True)
                if child.returncode != 0:
                    print(child.stderr, file=sys.stderr)
                    raise RuntimeError(f"{which} failed on '{dataset}'")
                run = json.loads(child.stdout.strip().splitlines()[-1])
                if which not in result or run["seconds"] < result[which]["seconds"]:
                    result[which] = run
        old, new = result["prototype"], result["package"]
        ratio = new["seconds"] / old["seconds"]
        same = old["answer"] == new["answer"]
        within = ratio <= MAX_TIME_RATIO
        ok = ok and same and within
        rows.append((dataset, old, new, ratio, same, within))
        print(f"  {dataset}: prototype {old['seconds']:.1f}s, package {new['seconds']:.1f}s",
              flush=True)
    print(f"\n{'dataset':<30} {'prototype':>18} {'package':>18} {'time ratio':>11}  same answer")
    for dataset, old, new, ratio, same, within in rows:
        print(f"{dataset:<30} {old['seconds']:>8.1f}s {old['peak_mb']:>6.0f}MB "
              f"{new['seconds']:>8.1f}s {new['peak_mb']:>6.0f}MB {ratio:>10.2f}"
              f"{'' if within else '!'}  {'yes' if same else 'NO'}")
    print(f"measure: time ratio at most {MAX_TIME_RATIO} on every dataset: "
          f"{'yes' if ok else 'NO'}")
    return ok


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part == "_one":
        run_one(sys.argv[2], sys.argv[3])
        sys.exit(0)
    if part not in ("all", "compare", "measure"):
        print(__doc__)
        sys.exit(2)
    passed = True
    if part in ("all", "compare"):
        passed = compare() and passed
    if part in ("all", "measure"):
        passed = measure() and passed
    sys.exit(0 if passed else 1)
