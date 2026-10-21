"""The core tables of the article (docs/analysis/12 section 6).

Run from the repository root:

    python experiments/core_tables.py               tables 1-7
    python experiments/core_tables.py --with-std1   also try every partition of STD1
                                                    (27,840,518 partitions, several minutes)

Everything is written to results/core/ as UTF-8:

    table1_correctness.csv ... table7_generated.csv   one file per table
    tables.md                                         every table, readable
    environment.json                                  versions, platform, commit
    timing.csv                                        every measured time

Every file except timing.csv is identical, byte for byte, on a second run: all
times are kept in timing.csv and nowhere else.

The result of --with-std1 is kept in table1_std1_exhaustive.csv (and its time in
timing_std1.csv); a normal run reads that file if it is there and never rewrites it.

Trying every partition uses the functions of tests/exhaustive.py, which compute
Ω′ independently of the package. For the datasets of the paper the partitions
are streamed: only the best one and the number tied with it are kept.
"""

import argparse
import csv
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from itertools import combinations
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
# The 810 generated datasets of table 7 come from the generator the package was
# checked with; it is the only thing taken from the prototype folder.
sys.path.insert(0, os.path.join(ROOT, "docs", "analysis", "proto"))

import numpy                                            # noqa: E402

import exhaustive                                       # noqa: E402
import omega_ckmeans                                    # noqa: E402
from omega_ckmeans import baselines                     # noqa: E402
from omega_ckmeans._evaluate import compare_omega       # noqa: E402

OUT = os.path.join(ROOT, "results", "core")
GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
GRADES5 = ["A", "B", "C", "D", "F"]
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]
STD1_FILE = "table1_std1_exhaustive.csv"

TIMES = []          # rows of timing.csv: (table, item, quantity, value)


def say(text):
    print(text, flush=True)


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------

def cuts_of(labels):
    return tuple(i for i in range(1, len(labels)) if labels[i] != labels[i - 1])


def sizes_of(n, cuts):
    bounds = [0, *cuts, n]
    return [b - a for a, b in zip(bounds[:-1], bounds[1:])]


def load_datasets():
    """The six main datasets, in the order of the tables."""
    folder = os.path.join(ROOT, "data", "cpd_paper")
    with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    out = {}
    for name, m in meta.items():
        with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        out[name] = dict(
            scores=[float(r["score"]) for r in rows], labels=m["labels"], U=m["U"], L=m["L"],
            printed={method: cuts_of([r[method] for r in rows]) for method in m["reported"]},
            reported=m["reported"])
    with open(os.path.join(ROOT, "data", "wgp_manual.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out["real"] = dict(
        scores=[float(r["score"]) for r in rows], labels=GRADES8, U=100, L=0,
        printed={"WGF-CPD by hand, round 1": cuts_of([r["grade_iter1"] for r in rows]),
                 "WGF-CPD by hand": cuts_of([r["grade_iter2"] for r in rows])},
        reported={})
    out["table3"] = dict(scores=TABLE3, labels=GRADES5, U=100, L=0,
                         printed={"A1": (2, 4, 13), "A2": (4, 13)}, reported={})
    return out


def generated(n, decimals, seed):
    """Class-like scores of table 6."""
    rng = random.Random(seed)
    return [min(100.0, max(0.0, round(rng.gauss(65, 12), decimals))) for _ in range(n)]


def labels_for(num_labels):
    if num_labels == 8:
        return GRADES8
    if num_labels == 5:
        return GRADES5
    return [f"G{i}" for i in range(1, num_labels + 1)]


# --------------------------------------------------------------------------
# trying every partition without keeping the partitions
# --------------------------------------------------------------------------

_job = {}


def _init_job(scores, num_labels, U, L):
    xs, upper, lower = exhaustive.to_grid(scores, U, L)
    _job.update(xs=xs, upper=upper, lower=lower, num_labels=num_labels,
                allowed=[c for c in range(1, len(xs)) if xs[c - 1] != xs[c]])


# A partition whose Ω′ in floating point is this far below the best seen cannot
# be the answer: the error of that arithmetic is about 1e-15 of the value. Only
# the partitions that survive this filter are compared exactly, which keeps the
# search quick while the decision itself stays exact.
NEAR = 1e-9
# How far apart two partitions can be in floating point and still be decided
# exactly. Counted only to show the filter is not deciding anything by itself.
CLOSE = 1e-12


def _try_chunk(task):
    """Every partition into n_groups groups whose first cut is allowed[first]
    (first is None: the single group).

    Returns (best, number tied with it, number tried, number close to the best);
    best is (key, cuts, Ω′) with the exact key of tests/exhaustive.py, which is
    built without any of the package's own comparisons."""
    n_groups, first = task
    xs, allowed = _job["xs"], _job["allowed"]
    num_labels, upper, lower = _job["num_labels"], _job["upper"], _job["lower"]
    if first is None:
        todo = [()]
    else:
        head = allowed[first]
        todo = ((head, *rest) for rest in combinations(allowed[first + 1:], n_groups - 2))
    best, tied, tried = None, 0, 0
    best_float = None
    survivors = []                  # Ω′ in floating point of everything compared exactly
    for cuts in todo:
        tried += 1
        o1, o2, o3, theta, Theta = exhaustive.omega(xs, cuts, num_labels, upper, lower)
        if theta > Theta:                           # the outer rule
            continue
        value = o1 * o2 * o3
        if best_float is not None and value < best_float - NEAR:
            continue                                # too far below to matter
        survivors.append(value)
        order = exhaustive.ExactOrder(*exhaustive.exact_omega(xs, cuts, num_labels,
                                                              upper, lower))
        key = (order, -exhaustive.withinss(xs, cuts), cuts)
        if best is None or order > best[0][0]:
            best, tied = (key, cuts, value), 1
            best_float = value if best_float is None else max(best_float, value)
        elif order == best[0][0]:
            tied += 1
            if key > best[0]:
                best = (key, cuts, value)
    # Partitions the filter kept but that the exact comparison then had to
    # separate: the distance is measured from this chunk's own best.
    close = 0 if best is None else sum(
        1 for v in survivors if CLOSE < abs(best[2] - v) <= NEAR)
    return best, tied, tried, close


def try_every_partition(scores, num_labels, U, L, processes=1):
    """The complete rule by trying every partition.
    Returns dict(N, cuts, omega, n_tied, tried) or None when nothing is allowed."""
    _init_job(scores, num_labels, U, L)
    n_allowed = len(_job["allowed"])
    tasks = []
    for n_groups in range(1, min(num_labels, n_allowed + 1) + 1):
        if n_groups == 1:
            tasks.append((1, None))
        else:
            tasks += [(n_groups, first) for first in range(n_allowed - (n_groups - 2))]

    if processes > 1:
        pool = Pool(processes, initializer=_init_job, initargs=(scores, num_labels, U, L))
        results = pool.imap_unordered(_try_chunk, tasks)
    else:
        pool = None
        results = map(_try_chunk, tasks)
    best, tied, tried, close = None, 0, 0, 0
    for chunk_best, chunk_tied, chunk_tried, chunk_close in results:
        tried += chunk_tried
        close += chunk_close
        if chunk_best is None:
            continue
        # The same exact comparison as inside a chunk, so where the work was
        # split makes no difference to the answer.
        if best is None or chunk_best[0][0] > best[0][0]:
            best, tied = chunk_best, chunk_tied
        elif chunk_best[0][0] == best[0][0]:
            tied += chunk_tied
            if chunk_best[0] > best[0]:
                best = chunk_best
    if pool is not None:
        pool.close()
        pool.join()
    if best is None:
        return None
    return dict(N=len(best[1]) + 1, cuts=tuple(best[1]), omega=best[2], n_tied=tied,
                tried=tried, close=close)


def n_partitions(n_distinct, num_labels):
    return sum(math.comb(n_distinct - 1, k - 1)
               for k in range(1, min(num_labels, n_distinct) + 1))


# --------------------------------------------------------------------------
# output helpers
# --------------------------------------------------------------------------

def write_csv(name, header, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(os.path.join(OUT, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def f4(x):
    return "" if x is None else f"{x:.4f}"


def f6(x):
    return "" if x is None else f"{x:.6f}"


def text(values):
    """A list of numbers as one CSV cell."""
    return " ".join(str(v) for v in values)


def yes_no(flag):
    return "yes" if flag else "no"


def timed(function, repeat=1):
    """(result, fastest time of `repeat` runs)."""
    fastest = None
    for _ in range(repeat):
        start = time.perf_counter()
        result = function()
        seconds = time.perf_counter() - start
        fastest = seconds if fastest is None else min(fastest, seconds)
    return result, fastest


# --------------------------------------------------------------------------
# table 1: correctness
# --------------------------------------------------------------------------

def table1(D):
    say("table 1: correctness")
    rows = []

    # Inner layer against trying every partition (the generator and seed of
    # tests/test_optimal_partition.py).
    rng = random.Random(41)
    datasets = comparisons = mismatches = 0
    for _ in range(3000):
        v, num_labels, U, L = exhaustive.random_small_case(rng)
        datasets += 1
        for require in (False, True):
            for k in range(1, num_labels + 1):
                expected = exhaustive.best_for_k(v, k, num_labels, U, L, require)
                got = omega_ckmeans.optimal_partition(v, k, num_labels, U, L,
                                                      require_theta_le_Theta=require)
                comparisons += 1
                if expected is None or got is None:
                    mismatches += (expected is None) != (got is None)
                elif (got.cuts != expected["cuts"]
                      or abs(got.evaluation.omega_prime - expected["omega"]) > 1e-12):
                    mismatches += 1
    rows.append(["inner layer, random small data", datasets, comparisons, mismatches, ""])

    # The complete rule against trying every partition (tests/test_grade.py).
    rng = random.Random(77)
    datasets = mismatches = cannot = 0
    for _ in range(1000):
        v, num_labels, U, L = exhaustive.random_small_case(rng)
        expected = exhaustive.best_overall(v, num_labels, U, L)
        got = omega_ckmeans.grade(v, [f"G{i}" for i in range(num_labels)], U, L)
        datasets += 1
        if expected is None or got.status != "ok":
            cannot += expected is None
            mismatches += (expected is None) != (got.status != "ok")
        elif (got.N != len(expected["cuts"]) + 1 or got.cuts != expected["cuts"]
              or got.n_tied != expected["n_tied"]):
            mismatches += 1
    rows.append(["complete rule, random small data", datasets, datasets, mismatches,
                 f"cannot grade: {cannot}"])
    write_csv("table1_correctness.csv",
              ["check", "datasets", "comparisons", "mismatches", "note"], rows)

    # The complete rule on the datasets small enough to try every partition.
    detail = []
    tried_total = seconds_total = 0
    for name in ("EMP1", "EMP2", "STD2", "table3"):
        d = D[name]
        found, seconds = timed(lambda: try_every_partition(
            d["scores"], len(d["labels"]), d["U"], d["L"]))
        ours = omega_ckmeans.grade(d["scores"], d["labels"], d["U"], d["L"])
        same = (found["N"] == ours.N and found["cuts"] == ours.cuts
                and abs(found["omega"] - ours.evaluation.omega_prime) <= 1e-12
                and found["n_tied"] == ours.n_tied)
        detail.append([name, found["tried"], found["N"], text(found["cuts"]),
                       f6(found["omega"]), found["n_tied"], ours.N, text(ours.cuts),
                       f6(ours.evaluation.omega_prime), ours.n_tied, yes_no(same)])
        TIMES.append(("1", name, "seconds to try every partition", f"{seconds:.3f}"))
        # Printed, not written to a result file: it says how much work the
        # floating-point filter left for the exact comparison.
        say(f"  {name}: {found['tried']:,} partitions, "
            f"{found['close']} separated by the exact comparison")
        tried_total += found["tried"]
        seconds_total += seconds
    write_csv("table1_exhaustive_datasets.csv",
              ["data", "partitions tried", "N (every partition)", "cuts (every partition)",
               "omega (every partition)", "tied (every partition)", "N (grade)", "cuts (grade)",
               "omega (grade)", "tied (grade)", "same"], detail)
    rate = tried_total / seconds_total
    TIMES.append(("1", "EMP1 EMP2 STD2 table3", "partitions tried per second, one process",
                  f"{rate:.0f}"))
    return rate


def run_std1(D, processes):
    say(f"table 1: every partition of STD1 with {processes} processes")
    d = D["STD1"]
    found, seconds = timed(lambda: try_every_partition(
        d["scores"], len(d["labels"]), d["U"], d["L"], processes))
    ours = omega_ckmeans.grade(d["scores"], d["labels"], d["U"], d["L"])
    same = (found["N"] == ours.N and found["cuts"] == ours.cuts
            and abs(found["omega"] - ours.evaluation.omega_prime) <= 1e-12
            and found["n_tied"] == ours.n_tied)
    write_csv(STD1_FILE,
              ["data", "partitions tried", "N (every partition)", "cuts (every partition)",
               "omega (every partition)", "tied (every partition)", "N (grade)", "cuts (grade)",
               "omega (grade)", "tied (grade)", "same"],
              [["STD1", found["tried"], found["N"], text(found["cuts"]), f6(found["omega"]),
                found["n_tied"], ours.N, text(ours.cuts), f6(ours.evaluation.omega_prime),
                ours.n_tied, yes_no(same)]])
    write_csv("timing_std1.csv", ["table", "item", "quantity", "value"],
              [["1", "STD1", "seconds to try every partition", f"{seconds:.1f}"],
               ["1", "STD1", "processes", processes],
               ["1", "STD1", "partitions tried per second, all processes",
                f"{found['tried'] / seconds:.0f}"]])
    say(f"  STD1: {found['tried']:,} partitions in {seconds:.0f}s, same as grade: {yes_no(same)}")
    say(f"  STD1: {found['close']} partitions separated by the exact comparison")


# --------------------------------------------------------------------------
# table 2: the paper's methods at the number of groups the paper prints
# --------------------------------------------------------------------------

def table2(D):
    say("table 2: re-creating the paper's partitions")
    rows = []
    for name in ("EMP1", "EMP2", "STD1", "STD2"):
        d = D[name]
        for method in baselines.METHODS:
            printed = d["printed"][method]
            own = baselines.partition_cuts(d["scores"], len(printed) + 1, d["U"], d["L"], method)
            rows.append([name, method, len(printed) + 1, text(printed), text(own),
                         yes_no(own == printed)])
    d = D["real"]
    tried = baselines.cpd_loop(d["scores"], 8, 100, 0, "WGF-CPD")[1]
    for round_name, result in zip(("WGF-CPD by hand, round 1", "WGF-CPD by hand"), tried):
        printed = d["printed"][round_name]
        rows.append(["real", "WGF-CPD", len(printed) + 1, text(printed), text(result.cuts),
                     yes_no(result.cuts == printed)])
    write_csv("table2_recreation.csv",
              ["data", "method", "N", "cuts printed or done by hand", "cuts re-written",
               "identical"], rows)


# --------------------------------------------------------------------------
# table 3: the paper's loop run to its end, and the main method
# --------------------------------------------------------------------------

def table3(D):
    say("table 3: the paper's loop and the main method")
    rows, summary = [], []
    for name, d in D.items():
        v, labels, U, L = d["scores"], d["labels"], d["U"], d["L"]
        results = {}
        for method in baselines.METHODS:
            chosen, tried = baselines.cpd_loop(v, len(labels), U, L, method)
            results[method] = chosen
            rows.append([name, method, chosen.N, f6(chosen.omega_prime),
                         yes_no(chosen.theta_le_Theta), text(r.N for r in tried),
                         text(sizes_of(len(v), chosen.cuts)), f4(d["reported"].get(method))])
        taken, result, _ = baselines.m_cpd(v, len(labels), U, L)
        rows.append([name, "M-CPD (" + taken + ")", result.N, f6(result.omega_prime),
                     yes_no(result.theta_le_Theta), "", text(sizes_of(len(v), result.cuts)), ""])
        ours = omega_ckmeans.grade(v, labels, U, L)
        e = ours.evaluation
        rows.append([name, "ours", ours.N, f6(e.omega_prime), yes_no(e.theta_le_Theta), "",
                     text(sizes_of(len(v), ours.cuts)), ""])
        if "Z-score" in d["reported"]:
            rows.append([name, "Z-score (printed only)", len(d["printed"]["Z-score"]) + 1, "",
                         "", "", "", f4(d["reported"]["Z-score"])])
        summary.append((name, results, taken, result, ours))
    write_csv("table3_loop.csv",
              ["data", "method", "N", "omega", "theta <= Theta", "groups tried in each round",
               "people per grade", "omega printed in the paper"], rows)
    return summary


# --------------------------------------------------------------------------
# table 4: distance from the ceiling at the same number of grades
# --------------------------------------------------------------------------

def table4(D):
    say("table 4: distance from the ceiling")
    rows = []
    for name, d in D.items():
        v, n_labels, U, L = d["scores"], len(d["labels"]), d["U"], d["L"]
        for method, cuts in d["printed"].items():
            if method == "Z-score" or method.endswith("round 1"):
                continue
            e = omega_ckmeans.evaluate_partition(v, cuts, n_labels, U, L)
            ceiling = omega_ckmeans.optimal_partition(v, e.N, n_labels, U, L).evaluation
            allowed = omega_ckmeans.optimal_partition(v, e.N, n_labels, U, L,
                                                      require_theta_le_Theta=True)
            share = e.omega_prime / ceiling.omega_prime if ceiling.omega_prime > 0 else None
            rows.append([name, method, e.N, yes_no(e.theta_le_Theta), f6(e.omega_prime),
                         f6(ceiling.omega_prime),
                         "" if share is None else f"{100 * share:.0f}",
                         "" if allowed is None else f6(allowed.evaluation.omega_prime)])
    write_csv("table4_ceiling.csv",
              ["data", "method", "N", "theta <= Theta", "omega",
               "ceiling: best omega at this N without the outer rule", "percent of the ceiling",
               "best omega at this N with theta <= Theta"], rows)


# --------------------------------------------------------------------------
# table 5: time on the main datasets against the number of partitions
# --------------------------------------------------------------------------

def table5(D, rate):
    say("table 5: time on the main datasets")
    rows = []
    for name, d in D.items():
        v, labels, U, L = d["scores"], d["labels"], d["U"], d["L"]
        n_distinct = len(set(v))
        count = n_partitions(n_distinct, len(labels))
        rows.append([name, len(v), n_distinct, len(labels), count])
        _, ours = timed(lambda: omega_ckmeans.grade(v, labels, U, L), repeat=3)
        _, m = timed(lambda: baselines.m_cpd(v, len(labels), U, L), repeat=3)
        limit = 30 if name == "real" else 5
        TIMES.append(("5", name, "seconds, main method (fastest of 3)", f"{ours:.3f}"))
        TIMES.append(("5", name, "seconds, M-CPD re-written (fastest of 3)", f"{m:.3f}"))
        TIMES.append(("5", name, f"main method within {limit} seconds", yes_no(ours <= limit)))
        # An estimate: the count divided by the rate measured on the small datasets.
        TIMES.append(("5", name, "estimated seconds to try every partition, one process",
                      f"{count / rate:.1f}"))
        if name == "real":
            TIMES.append(("5", name, "estimated days to try every partition, one process",
                          f"{count / rate / 86400:.1f}"))
    write_csv("table5_partitions.csv",
              ["data", "scores", "distinct scores", "labels", "partitions to try"], rows)


# --------------------------------------------------------------------------
# table 6: time as the data grows (generated data)
# --------------------------------------------------------------------------

def table6():
    say("table 6: time as the data grows")
    rows = []
    for decimals in (0, 1):
        for n in (50, 100, 200, 400):
            for labels in (GRADES5, GRADES8):
                seconds = []
                for seed in (1, 2, 3):
                    v = generated(n, decimals, seed)
                    r, t = timed(lambda: omega_ckmeans.grade(v, labels, 100, 0))
                    seconds.append(t)
                    rows.append([n, decimals, len(labels), seed, len(set(v)), r.N,
                                 f6(r.evaluation.omega_prime)])
                item = f"{n} students, {decimals} decimals, {len(labels)} labels"
                TIMES.append(("6", item, "seconds for seeds 1 2 3",
                              text(f"{t:.3f}" for t in seconds)))
                TIMES.append(("6", item, "median seconds", f"{statistics.median(seconds):.3f}"))
                if (n, decimals, len(labels)) == (400, 1, 8):
                    TIMES.append(("6", item, "median within 60 seconds",
                                  yes_no(statistics.median(seconds) <= 60)))
    write_csv("table6_scale.csv",
              ["students", "decimals", "labels", "seed", "distinct scores", "N", "omega"], rows)


# --------------------------------------------------------------------------
# table 7: the main method against M-CPD on 810 generated datasets
# --------------------------------------------------------------------------

class Tally:
    def __init__(self):
        self.count = self.passes = self.higher = self.equal = self.lower = 0
        self.lower_and_passes = self.cannot_grade = self.most_tied = 0
        self.taken = {method: 0 for method in baselines.METHODS}
        self.shares = []

    def add(self, taken, result, ours):
        self.count += 1
        self.taken[taken] += 1
        self.passes += result.theta_le_Theta
        if ours.status != "ok":
            self.cannot_grade += 1
            return
        self.most_tied = max(self.most_tied, ours.n_tied)
        mine, theirs = ours.evaluation, result
        # Exactly, as the package itself compares: values that are equal as
        # numbers count as equal however they were reached.
        sign = compare_omega(mine.exact_a, mine.exact_v, theirs.exact_a, theirs.exact_v)
        self.higher += sign > 0
        self.equal += sign == 0
        self.lower += sign < 0
        self.lower_and_passes += sign < 0 and result.theta_le_Theta
        # The share is a reported number, not a comparison, so it stays a float.
        if mine.omega_prime > 0:
            self.shares.append(theirs.omega_prime / mine.omega_prime)

    def row(self, label):
        shares = sorted(self.shares)
        # The middle value; of an even number of values, the upper of the two middle ones.
        median = shares[len(shares) // 2]
        return [label, self.count, self.taken["WGF-CPD"], self.taken["K-CPD"],
                self.taken["PAM-CPD"], self.passes, self.higher, self.equal, self.lower,
                self.lower_and_passes, self.cannot_grade, self.most_tied,
                f"{median:.3f}", f"{shares[0]:.3f}", f"{shares[-1]:.3f}"]


def table7():
    from audit_tie_and_letters import suite

    say("table 7: 810 generated datasets")
    by_suite, by_kind, by_labels, total = {}, {}, {}, Tally()
    start = time.perf_counter()
    for name in ("int", "int12", "dec1"):
        for seed, n, kind, num_labels, scores in suite(name):
            taken, result, _ = baselines.m_cpd(scores, num_labels, 100, 0)
            ours = omega_ckmeans.grade(scores, labels_for(num_labels), 100, 0)
            for tally in (by_suite.setdefault(name, Tally()), by_kind.setdefault(kind, Tally()),
                          by_labels.setdefault(num_labels, Tally()), total):
                tally.add(taken, result, ours)
        say(f"  {name}: done")
    TIMES.append(("7", "810 datasets", "seconds, both methods", f"{time.perf_counter() - start:.1f}"))
    rows = [by_suite[name].row("suite " + name) for name in ("int", "int12", "dec1")]
    rows.append(total.row("all"))
    rows += [by_kind[kind].row("distribution " + kind) for kind in by_kind]
    rows += [by_labels[k].row(f"{k} labels") for k in sorted(by_labels)]
    write_csv("table7_generated.csv",
              ["group", "datasets", "M-CPD takes WGF-CPD", "M-CPD takes K-CPD",
               "M-CPD takes PAM-CPD", "M-CPD result passes theta <= Theta", "our omega higher",
               "equal", "lower", "lower while M-CPD passes theta <= Theta", "we cannot grade",
               "most tied partitions of ours",
               "M-CPD omega as a share of ours: median", "lowest", "highest"], rows)


# --------------------------------------------------------------------------
# environment, tables.md
# --------------------------------------------------------------------------

def git(*args):
    try:
        out = subprocess.run(["git", "--no-optional-locks", "-c", "safe.directory=*", *args],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        return out.stdout.strip() if out.returncode == 0 else None
    except OSError:
        return None


def write_environment():
    """Versions, platform and commit. No machine name, user name or local path."""
    changed = git("status", "--porcelain", "--", "omega_ckmeans", "experiments", "tests", "data")
    info = {
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "numpy": numpy.__version__,
        "operating_system": f"{platform.system()} {platform.release()} ({platform.version()})",
        "architecture": platform.machine(),
        "processor": platform.processor(),
        "logical_processors": os.cpu_count(),
        "commit": git("rev-parse", "HEAD"),
        "code_and_data_differ_from_commit": None if changed is None else bool(changed),
    }
    with open(os.path.join(OUT, "environment.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
        f.write("\n")


def csv_as_markdown(name):
    rows = read_csv(name)
    header = list(rows[0].keys())
    return markdown_table(header, [[r[h] for h in header] for r in rows])


def write_tables_md():
    parts = [
        "# Core tables",
        "",
        "Written by `python experiments/core_tables.py`; do not edit by hand.",
        "Ω′ is written `omega`, θ `theta` and Θ `Theta` in the column names.",
        "Cuts are positions in the scores sorted from the highest: the number of scores above the cut.",
        "All measured times are in `timing.csv`; this file has none, so that it is identical on every run.",
        "",
        "## Table 1 — correctness",
        "",
        "The search against trying every partition, on random small data (2–12 scores, 1–9 labels).",
        "",
        csv_as_markdown("table1_correctness.csv"),
        "",
        "The complete rule against trying every partition, on the datasets small enough for it.",
        "",
        csv_as_markdown("table1_exhaustive_datasets.csv"),
        "",
    ]
    if os.path.exists(os.path.join(OUT, STD1_FILE)):
        parts += ["STD1, from a run with `--with-std1` (kept in `" + STD1_FILE + "`).", "",
                  csv_as_markdown(STD1_FILE), ""]
    else:
        parts += ["STD1 (27,840,518 partitions) has not been tried: run with `--with-std1`.", ""]
    parts += [
        "## Table 2 — the paper's methods re-written, at the number of groups the paper prints",
        "",
        "The re-written methods are stand-ins without randomness, not the paper's tool.",
        "For the real data the comparison is with WGF-CPD done by hand in a spreadsheet, two rounds.",
        "",
        csv_as_markdown("table2_recreation.csv"),
        "",
        "## Table 3 — the paper's loop run to its end, and the main method",
        "",
        "`M-CPD (X)`: M-CPD takes method X. `ours`: `omega_ckmeans.grade`.",
        "",
        csv_as_markdown("table3_loop.csv"),
        "",
        "## Table 4 — distance from the ceiling at the same number of grades",
        "",
        "Printed partitions of the paper, WGF-CPD done by hand on the real data, and A1, A2 of the",
        "paper's Table 3. The ceiling is the highest Ω′ of any partition into the same number of groups.",
        "",
        csv_as_markdown("table4_ceiling.csv"),
        "",
        "## Table 5 — partitions a search that tries everything would evaluate",
        "",
        "Sum of C(n′ − 1, N − 1) for N = 1 … |L|, n′ being the number of distinct scores.",
        "Times of the main method and of M-CPD re-written, and the estimated time of trying every",
        "partition, are in `timing.csv`.",
        "",
        csv_as_markdown("table5_partitions.csv"),
        "",
        "## Table 6 — generated class-like data of growing size",
        "",
        "`random.Random(seed).gauss(65, 12)`, rounded, clipped to 0–100; U = 100, L = 0.",
        "Times are in `timing.csv`.",
        "",
        csv_as_markdown("table6_scale.csv"),
        "",
        "## Table 7 — the main method against M-CPD re-written on 810 generated datasets",
        "",
        "U = 100, L = 0. The share is M-CPD's Ω′ divided by ours, over the datasets where ours is",
        "above 0; the median of an even number of values is the upper of the two middle ones.",
        "",
        csv_as_markdown("table7_generated.csv"),
        "",
    ]
    with open(os.path.join(OUT, "tables.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))


def main():
    parser = argparse.ArgumentParser(description="Core tables of the article.")
    parser.add_argument("--with-std1", action="store_true",
                        help="also try every partition of STD1 (several minutes)")
    parser.add_argument("--processes", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                        help="processes used by --with-std1")
    args = parser.parse_args()

    # The output has characters outside the Windows console code pages.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    os.makedirs(OUT, exist_ok=True)
    start = time.perf_counter()
    D = load_datasets()

    rate = table1(D)
    if args.with_std1:
        run_std1(D, args.processes)
    table2(D)
    table3(D)
    table4(D)
    table5(D, rate)
    table6()
    table7()
    write_environment()
    write_tables_md()

    if args.with_std1:
        TIMES.append(("all", "whole run", "seconds (including STD1)",
                      f"{time.perf_counter() - start:.1f}"))
    else:
        TIMES.append(("all", "whole run", "seconds", f"{time.perf_counter() - start:.1f}"))
    write_csv("timing.csv", ["table", "item", "quantity", "value"], TIMES)
    say(f"done in {time.perf_counter() - start:.0f}s: results/core/")


if __name__ == "__main__":
    main()
