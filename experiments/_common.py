"""What the experiment scripts share: the main datasets, the console and the output files.

    from _common import load_main_datasets, write_csv, markdown_table
    write_csv(OUT, "table.csv", header, rows)

Output files are UTF-8 with "\\n" line ends, so a second run writes the same
bytes. Not part of the omega_ckmeans package: nothing here grades anything.
"""

import csv
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
GRADES5 = ["A", "B", "C", "D", "F"]
# Table 3 of the CPD paper: 30 scores, U = 100, L = 0, five grades.
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]


def say(text):
    print(text, flush=True)


def utf8_console():
    """The output has characters outside the Windows console code pages."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")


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
# data
# --------------------------------------------------------------------------

def cuts_of(labels):
    """Cuts of a label column listed from the highest score: where the label changes."""
    return tuple(i for i in range(1, len(labels)) if labels[i] != labels[i - 1])


def read_wgp_manual():
    """Rows of data/wgp_manual.csv, highest score first: score, grade_iter1, grade_iter2."""
    with open(os.path.join(ROOT, "data", "wgp_manual.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_main_datasets():
    """The six main datasets, in the order of the tables.

    {name: dict(scores, labels, U, L, printed, reported)}: the four of the CPD
    paper, "real" (the 139 real scores) and "table3". `printed` holds the cuts
    of each partition printed in the paper or done by hand, `reported` the Ω′
    the paper reports for each method.
    """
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
    rows = read_wgp_manual()
    out["real"] = dict(
        scores=[float(r["score"]) for r in rows], labels=GRADES8, U=100, L=0,
        printed={"WGF-CPD by hand, round 1": cuts_of([r["grade_iter1"] for r in rows]),
                 "WGF-CPD by hand": cuts_of([r["grade_iter2"] for r in rows])},
        reported={})
    out["table3"] = dict(scores=TABLE3, labels=GRADES5, U=100, L=0,
                         printed={"A1": (2, 4, 13), "A2": (4, 13)}, reported={})
    return out


# --------------------------------------------------------------------------
# output files
# --------------------------------------------------------------------------

def write_csv(folder, name, header, rows):
    with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def f4(x):
    return "" if x is None else f"{x:.4f}"


def yes_no(flag):
    return "yes" if flag else "no"


def git(*args):
    try:
        out = subprocess.run(["git", "--no-optional-locks", "-c", "safe.directory=*", *args],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        return out.stdout.strip() if out.returncode == 0 else None
    except OSError:
        return None


def write_environment(folder):
    """environment.json: versions, platform and commit. No machine name, user name or local path."""
    import numpy    # only here: the rest of this module needs the standard library alone

    changed = git("status", "--porcelain", "--", "omega_ckmeans", "exhaustive.py", "experiments",
                  "tests", "data")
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
    with open(os.path.join(folder, "environment.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
        f.write("\n")
