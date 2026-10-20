"""The two figures of the article (docs/analysis/16 section 4).

Run from the repository root:

    python experiments/figures.py

Both are written to results/figures/ as PDF and PNG, 3.5 inches wide (one
column of a two-column page):

    figure1_table3.pdf / .png   the 30 scores of Table 3 of the CPD paper in
                                three rows - the partition printed in the paper
                                (A2), the re-written M-CPD and our rule - each
                                with its cuts and its three terms
    figure2_time.pdf / .png     seconds of our rule against the number of
                                distinct scores, both axes logarithmic, one
                                series per number of grades

Figure 2 reads only times of our rule on its own, never a time that includes
the comparison methods: table 6 of the core tier (every seed), the large
generated classes, and the Open University classes at both resolutions.

The files are identical byte for byte on a second run: the dates and the
producer name that would otherwise go into the PDF are fixed, and the
identifiers matplotlib derives from them are pinned.
"""

from __future__ import annotations

import csv
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

# A fixed timestamp keeps the PDF free of a date that changes between runs.
os.environ["SOURCE_DATE_EPOCH"] = "0"

import matplotlib                                       # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt                         # noqa: E402

import omega_ckmeans                                    # noqa: E402
from omega_ckmeans import baselines                     # noqa: E402

CORE = os.path.join(ROOT, "results", "core")
EXTENSION = os.path.join(ROOT, "results", "extension")
OUT = os.path.join(ROOT, "results", "figures")

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
# Checked for colour-vision deficiency, and the markers differ as well so the
# series stay apart in black and white.
SERIES = {5: ("#2a78d6", "o"), 8: ("#eb6834", "^")}
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]
GRADES5 = ["A", "B", "C", "D", "F"]

# No date and no software name: both would change from one run to the next.
PDF_METADATA = {"Creator": "", "Producer": "", "CreationDate": None}
PNG_METADATA = {"Software": None}

plt.rcParams.update({
    "font.family": "serif", "font.size": 7, "axes.edgecolor": MUTED,
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.linewidth": 0.6,
    # matplotlib derives element ids from this; pinning it keeps them stable.
    "svg.hashsalt": "omega-ckmeans",
})


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save(fig, stem):
    """Save one figure as PDF and PNG with no varying metadata."""
    fig.savefig(os.path.join(OUT, stem + ".pdf"), metadata=PDF_METADATA)
    fig.savefig(os.path.join(OUT, stem + ".png"), dpi=300, metadata=PNG_METADATA)


# --------------------------------------------------------------------------
# figure 1
# --------------------------------------------------------------------------

def figure1():
    rows = [("Paper A2", (4, 13)),
            ("M-CPD", baselines.m_cpd(TABLE3, 5, 100, 0)[1].cuts),
            ("Ours", omega_ckmeans.grade(TABLE3, GRADES5, 100, 0).cuts)]
    xs = sorted(TABLE3, reverse=True)
    fig, ax = plt.subplots(figsize=(3.5, 1.55))
    shown = []
    for y, (name, cuts) in enumerate(reversed(rows)):
        e = omega_ckmeans.evaluate_partition(TABLE3, cuts, 5, 100, 0)
        shown.append((name, e))
        seen = {}
        for x in xs:                        # equal scores are stacked upwards
            k = seen.get(x, 0)
            seen[x] = k + 1
            ax.plot(x, y + 0.11 * k, "o", ms=2.6, color=MUTED, mew=0)
        for c in cuts:                      # a cut sits midway between the scores it separates
            ax.plot([(xs[c - 1] + xs[c]) / 2] * 2, [y - 0.3, y + 0.42], color=INK, lw=1.0)
        ax.text(48.6, y, name, ha="right", va="center", color=INK)
        ax.text(83.6, y,
                f"Ω′ = {e.omega_prime:.4f}\n"
                f"Ω1 {e.omega1:.2f}  Ω2 {e.omega2:.2f}  Ω3 {e.omega3:.2f}",
                ha="left", va="center", color=INK, fontsize=5.5, linespacing=1.3)
    ax.set_xlim(49.5, 83)
    ax.set_ylim(-0.6, 2.7)
    ax.set_yticks([])
    for side in ("left", "right", "top"):
        ax.spines[side].set_visible(False)
    ax.set_xlabel("Score (30 students, |L| = 5, U = 100, L = 0)")
    fig.subplots_adjust(left=0.15, right=0.66, bottom=0.25, top=0.97)
    save(fig, "figure1_table3")
    plt.close(fig)
    return shown


# --------------------------------------------------------------------------
# figure 2
# --------------------------------------------------------------------------

def _core_points(points):
    """Table 6 of the core tier: every seed, one point each."""
    distinct = {}
    for r in read_csv(os.path.join(CORE, "table6_scale.csv")):
        key = (int(r["students"]), int(r["decimals"]), int(r["labels"]), int(r["seed"]))
        distinct[key] = int(r["distinct scores"])
    for r in read_csv(os.path.join(CORE, "timing.csv")):
        match = re.fullmatch(r"(\d+) students, (\d+) decimals, (\d+) labels", r["item"])
        if r["table"] != "6" or not match or r["quantity"] != "seconds for seeds 1 2 3":
            continue
        n, d, k = (int(g) for g in match.groups())
        for seed, seconds in zip((1, 2, 3), (float(v) for v in r["value"].split())):
            points[k].append((distinct[(n, d, k, seed)], seconds))


def _large_points(points):
    """The large generated classes of the extension tier; these use eight grades."""
    distinct = {}
    for r in read_csv(os.path.join(EXTENSION, "large_classes.csv")):
        distinct[(int(r["students"]), int(r["decimals"]))] = int(r["distinct scores"])
    for r in read_csv(os.path.join(EXTENSION, "timing.csv")):
        match = re.fullmatch(r"(\d+) students, (\d+) decimals", r["item"])
        if r["part"] != "large" or not match:
            continue
        points[8].append((distinct[(int(match.group(1)), int(match.group(2)))],
                          float(r["value"])))


def _open_university_points(points):
    """The Open University classes at both resolutions, our rule's own time."""
    distinct = {}
    for part, name in (("ou", "open_university.csv"),
                       ("ou-int", "open_university_whole.csv")):
        path = os.path.join(EXTENSION, name)
        if not os.path.exists(path):
            raise SystemExit(f"{name} is missing: run the {part} part first")
        for r in read_csv(path):
            distinct[(part, r["class"], int(r["grades"]))] = int(r["distinct scores"])
    found = 0
    for r in read_csv(os.path.join(EXTENSION, "timing.csv")):
        if r["part"] not in ("ou", "ou-int") or r["quantity"] != "seconds, ours":
            continue
        match = re.fullmatch(r"(.+), (\d+) grades", r["item"])
        if not match:
            continue
        name, grades = match.group(1), int(match.group(2))
        key = (r["part"], name, grades)
        if key not in distinct:
            raise SystemExit(f"no row for {key} in the Open University tables")
        points[grades].append((distinct[key], float(r["value"])))
        found += 1
    if not found:
        raise SystemExit('no "seconds, ours" rows for the Open University classes: '
                         "re-run the ou and ou-int parts")
    return found


def figure2():
    points = {5: [], 8: []}
    _core_points(points)
    _large_points(points)
    open_university = _open_university_points(points)

    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    for grades in sorted(points):
        colour, marker = SERIES[grades]
        series = sorted(points[grades])
        ax.plot([p[0] for p in series], [p[1] for p in series], marker, ms=4,
                color=colour, mew=0, alpha=0.9, linestyle="none",
                label=f"{grades} grades")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.grid(True, which="major", color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    for side in ("right", "top"):
        ax.spines[side].set_visible(False)
    ax.set_xlabel("Distinct scores n′")
    ax.set_ylabel("Seconds (our rule, one run)")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    save(fig, "figure2_time")
    plt.close(fig)
    return {k: len(v) for k, v in points.items()}, open_university


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    os.makedirs(OUT, exist_ok=True)

    for name, e in figure1():
        print(f"figure 1  {name:9} Ω′ = {e.omega_prime:.4f}  "
              f"Ω1 {e.omega1:.2f}  Ω2 {e.omega2:.2f}  Ω3 {e.omega3:.2f}")
    counts, open_university = figure2()
    print(f"figure 2  points per series: {counts}; "
          f"of these from the Open University classes: {open_university}")
    print(f"written to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
