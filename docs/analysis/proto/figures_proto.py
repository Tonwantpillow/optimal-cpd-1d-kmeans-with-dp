"""Prototype of figures 1 and 2 of the article outline (docs/analysis/16 section 4). Prototype only: the
figures of the article are to be produced by a script in experiments/ (16 section 8).
Run from the repository root:  python docs/analysis/proto/figures_proto.py <out_dir>
  figure 1  the 30 scores of Table 3 of the CPD paper; three rows: A2 as printed in the paper, the re-written
            M-CPD, our rule; each with its cuts and Omega1, Omega2, Omega3, Omega'
  figure 2  seconds of our rule against the number of distinct scores, log scale, one series per number of
            grades; from results/core/timing.csv (table 6, every seed) with results/core/table6_scale.csv,
            and results/extension/timing.csv with large_classes.csv (8 grades, one class per row)
Both are 3.5 inches wide (one IEEE column), saved as PDF and PNG.
"""
import _paths, csv, os, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import omega_ckmeans as K
from omega_ckmeans import baselines as B

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
SERIES = {5: ("#2a78d6", "o"), 8: ("#eb6834", "^")}       # validated: scripts/validate_palette.js, all pairs
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]
GRADES5 = ["A", "B", "C", "D", "F"]
plt.rcParams.update({"font.family": "serif", "font.size": 7, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.linewidth": 0.6})


def figure1(out):
    rows = [("Paper A2", (4, 13)),
            ("M-CPD", B.m_cpd(TABLE3, 5, 100, 0)[1].cuts),
            ("Ours", K.grade(TABLE3, GRADES5, 100, 0).cuts)]
    xs = sorted(TABLE3, reverse=True)
    fig, ax = plt.subplots(figsize=(3.5, 1.55))
    for y, (name, cuts) in enumerate(reversed(rows)):
        e = K.evaluate_partition(TABLE3, cuts, 5, 100, 0)
        counts = {}
        for x in xs:
            counts[x] = counts.get(x, 0) + 1
        seen = {}
        for x in xs:                                         # repeated scores stacked a little upwards
            k = seen.get(x, 0); seen[x] = k + 1
            ax.plot(x, y + 0.11 * k, "o", ms=2.6, color=MUTED, mew=0)
        for c in cuts:                                       # a cut sits midway between the two scores it separates
            ax.plot([(xs[c - 1] + xs[c]) / 2] * 2, [y - 0.3, y + 0.42], color=INK, lw=1.0)
        ax.text(48.6, y, name, ha="right", va="center", color=INK)
        ax.text(83.6, y, f"Ω′ = {e.omega_prime:.4f}\nΩ1 {e.omega1:.2f}  Ω2 {e.omega2:.2f}  Ω3 {e.omega3:.2f}",
                ha="left", va="center", color=INK, fontsize=5.5, linespacing=1.3)
    ax.set_xlim(49.5, 83); ax.set_ylim(-0.6, 2.7); ax.set_yticks([])
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel("Score (30 students, |L| = 5, U = 100, L = 0)")
    fig.subplots_adjust(left=0.15, right=0.66, bottom=0.25, top=0.97)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"figure1_table3.{ext}"), dpi=300)
    plt.close(fig)


def figure2(out):
    distinct = {}
    with open(os.path.join("results", "core", "table6_scale.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            distinct[(int(r["students"]), int(r["decimals"]), int(r["labels"]), int(r["seed"]))] = int(r["distinct scores"])
    points = {5: [], 8: []}
    with open(os.path.join("results", "core", "timing.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            m = re.match(r"(\d+) students, (\d+) decimals, (\d+) labels", r["item"])
            if r["table"] == "6" and m and r["quantity"] == "seconds for seeds 1 2 3":
                n, d, k = map(int, m.groups())
                for seed, sec in zip((1, 2, 3), map(float, r["value"].split())):
                    points[k].append((distinct[(n, d, k, seed)], sec))
    large = {}
    with open(os.path.join("results", "extension", "large_classes.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            large[(int(r["students"]), int(r["decimals"]))] = int(r["distinct scores"])
    with open(os.path.join("results", "extension", "timing.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            m = re.match(r"(\d+) students, (\d+) decimals", r["item"])
            if r["part"] == "large" and m:
                points[8].append((large[tuple(map(int, m.groups()))], float(r["value"])))
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    for k, pts in points.items():
        color, marker = SERIES[k]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker, ms=4, color=color, mew=0, alpha=0.9,
                label=f"{k} grades", linestyle="none")
    ax.set_yscale("log"); ax.set_xscale("log")
    ax.grid(True, which="major", color=GRID, lw=0.5); ax.set_axisbelow(True)
    for s in ("right", "top"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel("Distinct scores n′"); ax.set_ylabel("Seconds (our rule, one run)")
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"figure2_time.{ext}"), dpi=300)
    plt.close(fig)
    return {k: len(v) for k, v in points.items()}


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    figure1(out)
    print("figure 2 points per series:", figure2(out))
