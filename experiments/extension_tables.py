"""The extension tables of the article (docs/analysis/15 sections 3 to 7).

Run from the repository root, one part at a time:

    python experiments/extension_tables.py uci           section 3.4, 32 rows
    python experiments/extension_tables.py ou            section 3.3, the public classes
    python experiments/extension_tables.py ou-int        section 3.2, the same at whole numbers
    python experiments/extension_tables.py stability     section 4
    python experiments/extension_tables.py bounds        section 5
    python experiments/extension_tables.py large         section 6
    python experiments/extension_tables.py case          section 7
    python experiments/extension_tables.py tables        rebuild tables.md from the csv files

Each part writes its own files to results/extension/ as soon as it finishes, so
the parts can be run separately and in any order. `ou`, `ou-int` and
`bounds-ou` say so plainly and stop if the data is not there; they never skip
in silence.

Every file except timing.csv is identical, byte for byte, on a second run: all
measured times are kept in timing.csv and nowhere else.

Only the package's own functions are used for grading. The reference behaviour
for the stability and bounds parts is docs/analysis/15 section 8 (the pilots
are read, never imported).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import numpy                                            # noqa: E402

import omega_ckmeans                                    # noqa: E402
from omega_ckmeans import baselines                     # noqa: E402
from omega_ckmeans._grid import build_grid              # noqa: E402

import read_open_university                             # noqa: E402
import read_uci                                         # noqa: E402

OUT = os.path.join(ROOT, "results", "extension")
GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
GRADES5 = ["A", "B", "C", "D", "F"]
METHODS = ("ours", "WGF-CPD", "K-CPD", "PAM-CPD", "M-CPD")
BASELINES = ("WGF-CPD", "K-CPD", "PAM-CPD")

TIMES = []          # rows of timing.csv: (part, item, quantity, value)


def say(text):
    print(text, flush=True)


class Stop(Exception):
    """A criterion of docs/analysis/15 was not met: stop, do not adjust anything."""


# --------------------------------------------------------------------------
# output helpers (the same shapes as experiments/core_tables.py)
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


def yes_no(flag):
    return "yes" if flag else "no"


def plain(x):
    """A float without a trailing .0, so whole numbers read as whole numbers."""
    return f"{x:g}"


# --------------------------------------------------------------------------
# grading one class with every method
# --------------------------------------------------------------------------

def letters_of(scores, cuts, labels, U, L):
    """(grade of every student in input order, N, grades had to be taken from the top).

    The letters follow place_labels; when a result leaves more grades unused
    than it has qualifying gaps (θ > Θ) the groups take the grades from the
    top and that is counted (docs/analysis/15 section 2).
    """
    placed = omega_ckmeans.place_labels(scores, cuts, labels, U, L)
    fallback = placed is None
    if fallback:
        placed = labels[:len(cuts) + 1]
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    bounds = [0, *cuts, len(scores)]
    out = [None] * len(scores)
    for label, a, b in zip(placed, bounds[:-1], bounds[1:]):
        for position in range(a, b):
            out[order[position]] = label
    return out, len(cuts) + 1, fallback


def all_methods(scores, labels, U, L):
    """{method: dict(letters, N, omega, passes, evaluation)} plus the M-CPD winner and our ties.

    `passes` is θ <= Θ: False means the letters had to be taken from the top.
    """
    result = omega_ckmeans.grade(scores, labels, U, L)
    if result.status != "ok":
        raise Stop(f"a class could not be graded: {result.status}")
    out = {"ours": dict(letters=list(result.score_labels), N=result.N,
                        omega=result.evaluation.omega_prime, passes=True,
                        evaluation=result.evaluation)}
    winner, _, results = baselines.m_cpd(scores, len(labels), U, L)
    for name, evaluation in results.items():
        letters, n_groups, fallback = letters_of(scores, evaluation.cuts, labels, U, L)
        out[name] = dict(letters=letters, N=n_groups, omega=evaluation.omega_prime,
                         passes=not fallback, evaluation=evaluation)
    out["M-CPD"] = out[winner]
    return out, winner, result.n_tied


def per_grade(letters, labels):
    return "/".join(str(sum(1 for x in letters if x == g)) for g in labels)


def check_theorem_3(methods, where):
    """Our Ω′ must be at least M-CPD's whenever M-CPD's result passes θ <= Θ."""
    m = methods["M-CPD"]
    if not m["passes"]:
        return
    ours = methods["ours"]["evaluation"]
    theirs = m["evaluation"]
    from omega_ckmeans._evaluate import compare_omega
    if compare_omega(ours.exact_a, ours.exact_v, theirs.exact_a, theirs.exact_v) < 0:
        raise Stop(f"{where}: our omega {ours.omega_prime:.6f} is below M-CPD's "
                   f"{theirs.omega_prime:.6f} although M-CPD passes theta <= Theta")


def timed(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


LIMIT_SECONDS = 15 * 60


def graded_within_the_limit(seconds, where):
    if seconds > LIMIT_SECONDS:
        raise Stop(f"{where}: one grading took {seconds:.0f}s, over the {LIMIT_SECONDS}s limit")


# --------------------------------------------------------------------------
# part a: the UCI classes (docs/analysis/15 section 3.4)
# --------------------------------------------------------------------------

UCI_TABLES = (("G3", "G3", False), ("G1", "G1", False), ("G2", "G2", False),
              ("G3 without the zeros", "G3", True))

UCI_HEADER = ["table", "class", "grades", "students", "distinct scores",
              "ours N", "ours omega", "ours tied",
              "WGF-CPD N", "WGF-CPD omega", "WGF-CPD passes",
              "K-CPD N", "K-CPD omega", "K-CPD passes",
              "PAM-CPD N", "PAM-CPD omega", "PAM-CPD passes",
              "M-CPD takes", "students per grade ours", "students per grade M-CPD"]


def part_uci():
    rows = []
    for title, column, drop in UCI_TABLES:
        for klass in read_uci.load_classes(column, drop):
            scores = list(klass.scores)
            for labels in (GRADES5, GRADES8):
                where = f"UCI {title} {klass.name} {len(labels)} grades"
                methods, winner, tied = all_methods(scores, labels, klass.U, klass.L)
                check_theorem_3(methods, where)
                row = [title, klass.name, len(labels), len(scores), len(set(scores)),
                       methods["ours"]["N"], f4(methods["ours"]["omega"]), tied]
                for name in BASELINES:
                    m = methods[name]
                    row += [m["N"], f4(m["omega"]), yes_no(m["passes"])]
                row += [winner, per_grade(methods["ours"]["letters"], labels),
                        per_grade(methods["M-CPD"]["letters"], labels)]
                rows.append(row)
    write_csv("uci.csv", UCI_HEADER, rows)
    say(f"uci: {len(rows)} rows -> results/extension/uci.csv")
    return rows


# --------------------------------------------------------------------------
# part b: the Open University classes (docs/analysis/15 section 3.3)
# --------------------------------------------------------------------------

OU_HEADER = ["class", "grades", "decimals", "students", "distinct scores",
             "ours N", "ours omega", "ours tied",
             "WGF-CPD N", "WGF-CPD omega", "WGF-CPD passes",
             "K-CPD N", "K-CPD omega", "K-CPD passes",
             "PAM-CPD N", "PAM-CPD omega", "PAM-CPD passes",
             "M-CPD takes", "students per grade ours", "students per grade M-CPD",
             "seconds ours", "seconds M-CPD"]


def require_open_university():
    folder = read_open_university.FOLDER
    if not os.path.isdir(folder):
        raise Stop("the Open University data is not in data/public/"
                   "open_university_learning_analytics/: this part cannot run")
    return read_open_university.load_classes


def part_ou(decimals=1):
    """The Open University table at one resolution.

    decimals=1 is the main table (docs/analysis/15 section 3.3); decimals=0 is
    the supplementary one at whole numbers that section 3.2 asks for, where the
    reader rounds half up from the exact total rather than from the one-decimal
    value.
    """
    name_of = {1: "open_university.csv", 0: "open_university_whole.csv"}
    if decimals not in name_of:
        raise ValueError("decimals must be 0 or 1")
    tag = "ou" if decimals == 1 else "ou-int"
    load = require_open_university()
    classes = load(decimals)
    if not classes:
        raise Stop("no Open University class qualifies; nothing to report")
    rows = []
    for klass in classes:
        scores = list(klass.scores)
        for labels in (GRADES5, GRADES8):
            where = f"Open University {klass.name} {len(labels)} grades"
            # Our method on its own, which is what the article's time table and
            # figure need; `all_methods` below also runs the three comparison
            # methods, so its time is the two together.
            _, ours_seconds = timed(
                lambda: omega_ckmeans.grade(scores, labels, klass.U, klass.L))
            graded_within_the_limit(ours_seconds, where)
            (methods, winner, tied), seconds = timed(
                lambda: all_methods(scores, labels, klass.U, klass.L))
            graded_within_the_limit(seconds, where)
            check_theorem_3(methods, where)
            _, mcpd_seconds = timed(
                lambda: baselines.m_cpd(scores, len(labels), klass.U, klass.L))
            row = [klass.name, len(labels), decimals, len(scores), len(set(scores)),
                   methods["ours"]["N"], f4(methods["ours"]["omega"]), tied]
            for name in BASELINES:
                m = methods[name]
                row += [m["N"], f4(m["omega"]), yes_no(m["passes"])]
            row += [winner, per_grade(methods["ours"]["letters"], labels),
                    per_grade(methods["M-CPD"]["letters"], labels)]
            rows.append(row)
            TIMES.append((tag, f"{klass.name}, {len(labels)} grades",
                          "seconds, ours", f"{ours_seconds:.3f}"))
            TIMES.append((tag, f"{klass.name}, {len(labels)} grades",
                          "seconds, ours and the three methods", f"{seconds:.3f}"))
            TIMES.append((tag, f"{klass.name}, {len(labels)} grades",
                          "seconds, M-CPD", f"{mcpd_seconds:.3f}"))
            row += [f"{seconds:.3f}", f"{mcpd_seconds:.3f}"]
            say(f"  {klass.name:12} {len(labels)} grades  "
                f"ours {ours_seconds:6.1f}s  with the three methods {seconds:6.1f}s")
    # The time columns must not sit in the table that has to match byte for byte.
    write_csv(name_of[decimals], OU_HEADER[:-2], [r[:-2] for r in rows])
    say(f"{tag}: {len(rows)} rows -> results/extension/{name_of[decimals]}")
    return rows


# --------------------------------------------------------------------------
# parts c: stability (docs/analysis/15 section 4)
# --------------------------------------------------------------------------

def step_of(scores, U, L):
    """1% of (U - L), never below the resolution of the scores, as a multiple of it."""
    unit = 10.0 ** -build_grid(scores, U, L).decimals
    return max(unit, round((U - L) / 100 / unit) * unit)


_job = {}


def _init_stability(scores, labels, U, L, step, digits):
    _job.update(scores=scores, labels=labels, U=U, L=L, step=step, digits=digits,
                base=all_methods(scores, labels, U, L)[0])


def _one_trial(task):
    """One student's score moved one step; how many OTHERS get a different grade."""
    i, sign = task
    j = _job
    scores = list(j["scores"])
    moved = round(min(j["U"], max(j["L"], scores[i] + sign * j["step"])), j["digits"])
    if moved == scores[i]:
        return None                                 # at a bound: not a trial
    scores[i] = moved
    now = all_methods(scores, j["labels"], j["U"], j["L"])[0]
    out = {}
    for method in METHODS:
        base = j["base"][method]
        others = sum(1 for p in range(len(scores))
                     if p != i and now[method]["letters"][p] != base["letters"][p])
        out[method] = (others, now[method]["N"] != base["N"], not now[method]["passes"])
    return out


STABILITY_HEADER = ["dataset", "grades", "step", "trials", "method",
                    "others changed mean", "others changed most",
                    "trials with none", "trials where N changed",
                    "trials with grades from the top"]


def _stability_rows(name, scores, labels, U, L, processes):
    step = step_of(scores, U, L)
    digits = build_grid(scores, U, L).decimals + 2
    tasks = [(i, sign) for i in range(len(scores)) for sign in (+1, -1)]
    start = time.perf_counter()
    if processes > 1:
        with Pool(processes, initializer=_init_stability,
                  initargs=(scores, labels, U, L, step, digits)) as pool:
            results = [r for r in pool.map(_one_trial, tasks, chunksize=4) if r is not None]
    else:
        _init_stability(scores, labels, U, L, step, digits)
        results = [r for r in map(_one_trial, tasks) if r is not None]
    seconds = time.perf_counter() - start
    TIMES.append(("stability", f"{name}, {len(labels)} grades", "seconds", f"{seconds:.1f}"))
    rows = []
    for method in METHODS:
        changed = sorted(r[method][0] for r in results)
        rows.append([name, len(labels), plain(step), len(results), method,
                     f"{statistics.mean(changed):.2f}", changed[-1],
                     sum(1 for x in changed if x == 0),
                     sum(r[method][1] for r in results),
                     sum(r[method][2] for r in results)])
    say(f"  {name:12} {len(labels)} grades  {len(results)} trials  {seconds:6.0f}s")
    return rows


def main_datasets():
    """The six main datasets, read the way core_tables.py reads them."""
    folder = os.path.join(ROOT, "data", "cpd_paper")
    with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    out = {}
    for name, m in meta.items():
        with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        out[name] = dict(scores=[float(r["score"]) for r in rows],
                         labels=m["labels"], U=m["U"], L=m["L"])
    with open(os.path.join(ROOT, "data", "wgp_manual.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out["real"] = dict(scores=[float(r["score"]) for r in rows],
                       labels=GRADES8, U=100, L=0)
    out["table3"] = dict(
        scores=[82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
                57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50],
        labels=GRADES5, U=100, L=0)
    return out


def part_stability(processes):
    rows = []
    for name, d in main_datasets().items():
        rows += _stability_rows(name, [float(x) for x in d["scores"]],
                                d["labels"], d["U"], d["L"], processes)
    for klass in read_uci.load_classes("G3"):
        for labels in (GRADES5, GRADES8):
            rows += _stability_rows(klass.name, list(klass.scores), labels,
                                    klass.U, klass.L, processes)
    write_csv("stability.csv", STABILITY_HEADER, rows)
    say(f"stability: {len(rows)} rows -> results/extension/stability.csv")
    return rows


# --------------------------------------------------------------------------
# part d: sensitivity to U and L (docs/analysis/15 section 5)
# --------------------------------------------------------------------------

BOUNDS_HEADER = ["dataset", "grades", "highest score", "lowest score", "method",
                 "declared N", "declared omega", "declared changed",
                 "U = highest N", "U = highest omega", "U = highest changed",
                 "L = lowest N", "L = lowest omega", "L = lowest changed",
                 "both N", "both omega", "both changed"]


def _bounds_rows(name, scores, labels, U, L):
    base = all_methods(scores, labels, U, L)[0]
    runs = []
    for U2, L2 in ((U, L), (max(scores), L), (U, min(scores)), (max(scores), min(scores))):
        if (U2, L2) == (U, L):
            runs.append(base)                       # the declared run is never repeated
        else:
            runs.append(all_methods(scores, labels, U2, L2)[0])
    rows = []
    for method in ("ours", "M-CPD"):
        row = [name, len(labels), plain(max(scores)), plain(min(scores)), method]
        for now in runs:
            changed = sum(1 for a, b in zip(now[method]["letters"], base[method]["letters"])
                          if a != b)
            row += [now[method]["N"], f4(now[method]["omega"]), changed]
        rows.append(row)
    return rows


def part_bounds(with_ou=True):
    rows = []
    for name, d in main_datasets().items():
        rows += _bounds_rows(name, [float(x) for x in d["scores"]],
                             d["labels"], d["U"], d["L"])
    for klass in read_uci.load_classes("G3"):
        for labels in (GRADES5, GRADES8):
            rows += _bounds_rows(klass.name, list(klass.scores), labels, klass.U, klass.L)
    write_csv("bounds.csv", BOUNDS_HEADER, rows)
    say(f"bounds: {len(rows)} rows -> results/extension/bounds.csv")
    if with_ou:
        part_bounds_ou()
    return rows


def part_bounds_ou(decimals=1):
    """The Open University half, which can be run on its own."""
    load = require_open_university()
    rows = []
    for klass in load(decimals):
        for labels in (GRADES5, GRADES8):
            where = f"bounds Open University {klass.name} {len(labels)} grades"
            got, seconds = timed(lambda: _bounds_rows(klass.name, list(klass.scores),
                                                      labels, klass.U, klass.L))
            graded_within_the_limit(seconds, where)
            rows += got
            TIMES.append(("bounds", f"{klass.name}, {len(labels)} grades",
                          "seconds, four runs", f"{seconds:.1f}"))
            say(f"  {klass.name:12} {len(labels)} grades  {seconds:6.0f}s")
    write_csv("bounds_open_university.csv", BOUNDS_HEADER, rows)
    say(f"bounds (Open University): {len(rows)} rows "
        "-> results/extension/bounds_open_university.csv")
    return rows


# --------------------------------------------------------------------------
# part e: large classes (docs/analysis/15 section 6)
# --------------------------------------------------------------------------

LARGE_SIZES = ((500, 0), (500, 1), (500, 2), (1000, 0), (1000, 1), (1000, 2),
               (2000, 0), (2000, 1))
LARGE_HEADER = ["students", "decimals", "distinct scores", "N", "tied"]


def generated_class(n, decimals):
    """The generated class of section 6: the same numbers on every machine."""
    rng = random.Random(1)
    return [min(100.0, max(0.0, round(rng.gauss(65, 15), decimals))) for _ in range(n)]


def part_large():
    rows = []
    for n, decimals in LARGE_SIZES:
        scores = generated_class(n, decimals)
        where = f"large {n} students, {decimals} decimals"
        result, seconds = timed(lambda: omega_ckmeans.grade(scores, GRADES8, 100, 0))
        graded_within_the_limit(seconds, where)
        rows.append([n, decimals, len(set(scores)), result.N, result.n_tied])
        TIMES.append(("large", f"{n} students, {decimals} decimals", "seconds",
                      f"{seconds:.1f}"))
        say(f"  {n:5} students, {decimals} decimals  distinct {len(set(scores)):4}  "
            f"N={result.N}  tied={result.n_tied}  {seconds:7.1f}s")
    write_csv("large_classes.csv", LARGE_HEADER, rows)
    say(f"large: {len(rows)} rows -> results/extension/large_classes.csv")
    return rows


# --------------------------------------------------------------------------
# part f: the case study (docs/analysis/15 section 7)
# --------------------------------------------------------------------------

CASE_HEADER = ["grade", "ours students", "ours highest", "ours lowest",
               "WGF-CPD by hand students"]
CASE_CROSS_HEADER = ["ours \\ by hand"] + GRADES8 + ["total"]
CASE_TERMS_HEADER = ["method", "N", "omega", "omega1", "omega2", "omega3"]


def case_data():
    with open(os.path.join(ROOT, "data", "wgp_manual.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return ([float(r["score"]) for r in rows], [r["grade_iter2"] for r in rows])


def part_case():
    scores, by_hand = case_data()
    result = omega_ckmeans.grade(scores, GRADES8, 100, 0)
    ours = list(result.score_labels)

    rows = []
    for grade in GRADES8:
        mine = [s for s, g in zip(scores, ours) if g == grade]
        theirs = sum(1 for g in by_hand if g == grade)
        rows.append([grade, len(mine),
                     plain(max(mine)) if mine else "", plain(min(mine)) if mine else "",
                     theirs])
    write_csv("case_study.csv", CASE_HEADER, rows)

    # the two gradings against each other
    cross = []
    for mine in GRADES8:
        row = [mine]
        for theirs in GRADES8:
            row.append(sum(1 for a, b in zip(ours, by_hand) if a == mine and b == theirs))
        row.append(sum(1 for a in ours if a == mine))
        cross.append(row)
    cross.append(["total"] + [sum(1 for b in by_hand if b == g) for g in GRADES8]
                 + [len(scores)])
    write_csv("case_study_crosstab.csv", CASE_CROSS_HEADER, cross)

    # Ω1, Ω2, Ω3 of both gradings
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    sorted_by_hand = [by_hand[i] for i in order]
    cuts = tuple(i for i in range(1, len(scores))
                 if sorted_by_hand[i] != sorted_by_hand[i - 1])
    theirs = omega_ckmeans.evaluate_partition(scores, cuts, len(GRADES8), 100, 0)
    mine = result.evaluation
    terms = [["ours", mine.N, f4(mine.omega_prime), f4(mine.omega1), f4(mine.omega2),
              f4(mine.omega3)],
             ["WGF-CPD by hand", theirs.N, f4(theirs.omega_prime), f4(theirs.omega1),
              f4(theirs.omega2), f4(theirs.omega3)]]
    write_csv("case_study_terms.csv", CASE_TERMS_HEADER, terms)

    same = sum(1 for a, b in zip(ours, by_hand) if a == b)
    higher = sum(1 for a, b in zip(ours, by_hand) if GRADES8.index(a) < GRADES8.index(b))
    lower = sum(1 for a, b in zip(ours, by_hand) if GRADES8.index(a) > GRADES8.index(b))
    write_csv("case_study_summary.csv", ["quantity", "students"],
              [["same grade under both", same], ["ours higher", higher],
               ["ours lower", lower], ["students", len(scores)]])
    say(f"case: same {same}, ours higher {higher}, ours lower {lower} "
        "-> results/extension/case_study*.csv")
    return rows


# --------------------------------------------------------------------------
# environment, timing and tables.md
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


def append_times():
    """Times are added to timing.csv, so parts run separately all keep theirs."""
    if not TIMES:
        return
    path = os.path.join(OUT, "timing.csv")
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            rows = [r for r in csv.reader(f)][1:]
    keep = {(r[0], r[1], r[2]) for r in TIMES}
    rows = [r for r in rows if (r[0], r[1], r[2]) not in keep]
    write_csv("timing.csv", ["part", "item", "quantity", "value"],
              rows + [list(t) for t in TIMES])


def csv_as_markdown(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return f"*{name} has not been produced yet.*"
    rows = read_csv(name)
    if not rows:
        return f"*{name} is empty.*"
    header = list(rows[0].keys())
    return markdown_table(header, [[r[h] for h in header] for r in rows])


SECTIONS = [
    ("The UCI classes", "uci.csv", "docs/analysis/15 section 3.4."),
    ("The Open University classes", "open_university.csv",
     "docs/analysis/15 section 3.3; scores rounded to one decimal place."),
    ("The Open University classes at whole numbers", "open_university_whole.csv",
     "docs/analysis/15 section 3.2, the supplementary table: the same classes with "
     "the scores rounded half up to whole numbers from the exact total."),
    ("Stability when one score moves", "stability.csv",
     "docs/analysis/15 section 4: every student in turn, one step up and one step down."),
    ("Sensitivity to U and L", "bounds.csv", "docs/analysis/15 section 5."),
    ("Sensitivity to U and L, the Open University classes",
     "bounds_open_university.csv", "docs/analysis/15 section 5."),
    ("Large classes", "large_classes.csv",
     "docs/analysis/15 section 6; times are in timing.csv."),
    ("Case study: the grades of each method", "case_study.csv",
     "docs/analysis/15 section 7."),
    ("Case study: the two gradings against each other", "case_study_crosstab.csv", ""),
    ("Case study: the terms of the measure", "case_study_terms.csv", ""),
    ("Case study: students in common", "case_study_summary.csv", ""),
]


def write_tables_md():
    parts = [
        "# Extension tables",
        "",
        "Written by `python experiments/extension_tables.py`; do not edit by hand.",
        "Ω′ is written `omega`, θ `theta` and Θ `Theta` in the column names.",
        "Times are in `timing.csv` and nowhere else, so every other file is the same",
        "byte for byte on a second run.",
        "",
    ]
    for title, name, note in SECTIONS:
        parts += [f"## {title}", ""]
        if note:
            parts += [note, ""]
        parts += [csv_as_markdown(name), ""]
    with open(os.path.join(OUT, "tables.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))
    say("tables.md written")


# --------------------------------------------------------------------------

PARTS = ("uci", "ou", "ou-int", "stability", "bounds", "bounds-ou", "large", "case",
         "tables")


def main():
    parser = argparse.ArgumentParser(description="Extension tables of the article.")
    parser.add_argument("part", choices=PARTS, help="which part to run")
    parser.add_argument("--processes", type=int, default=1,
                        help="processes for the stability part (at most 4)")
    args = parser.parse_args()

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    os.makedirs(OUT, exist_ok=True)
    start = time.perf_counter()

    try:
        if args.part == "uci":
            part_uci()
        elif args.part == "ou":
            part_ou()
        elif args.part == "ou-int":
            part_ou(decimals=0)
        elif args.part == "stability":
            part_stability(max(1, min(4, args.processes)))
        elif args.part == "bounds":
            part_bounds(with_ou=False)
        elif args.part == "bounds-ou":
            part_bounds_ou()
        elif args.part == "large":
            part_large()
        elif args.part == "case":
            part_case()
    except Stop as stop:
        say(f"STOPPED: {stop}")
        return 2

    if args.part != "tables":
        TIMES.append((args.part, "whole part", "seconds", f"{time.perf_counter() - start:.1f}"))
        append_times()
        write_environment()
    write_tables_md()
    say(f"done in {time.perf_counter() - start:.0f}s: results/extension/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
