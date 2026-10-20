"""Pilot runs behind docs/analysis/15 section 3.4: the four classes of the UCI Student Performance data.
Run from the repository root:  python docs/analysis/proto/pilot_public_uci.py <part>
  main                  our rule and the re-written methods on G3, then G1, G2 and G3 without the zeros;
                        5 and 8 grades, U = 20, L = 0
  bounds                G3: the declared U and L replaced by the highest / lowest score in the data
  stability [processes] G3: every student in turn, score moved up and down by one step (see pilot_extension.py)

A class is a subject and a school (mat-GP, mat-MS, por-GP, por-MS). Every line printed is a row of a table
of docs/analysis/15. Uses the package and omega_ckmeans.baselines only; nothing is random.
"""
import _paths, csv, os, statistics, sys
from multiprocessing import Pool

import omega_ckmeans as K
from omega_ckmeans import baselines as B
from omega_ckmeans._grid import build_grid

FOLDER = os.path.join("data", "public", "uci_student_performance")
G5 = ["A", "B", "C", "D", "F"]
G8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
U, L = 20, 0
METHODS = ("ours", "WGF-CPD", "K-CPD", "PAM-CPD", "M-CPD")


def classes(column="G3", drop_zero=False):
    out = {}
    for subject, name in (("mat", "student-mat.csv"), ("por", "student-por.csv")):
        with open(os.path.join(FOLDER, name), encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
        for school in ("GP", "MS"):
            v = [int(r[column]) for r in rows if r["school"] == school]
            out[f"{subject}-{school}"] = [x for x in v if x != 0] if drop_zero else v
    return out


def letters_of(scores, cuts, labels, U, L):
    placed = K.place_labels(scores, cuts, labels, U, L); fallback = placed is None
    if fallback:
        placed = labels[:len(cuts) + 1]
    order = sorted(range(len(scores)), key=lambda i: -scores[i]); bounds = [0, *cuts, len(scores)]; out = [None] * len(scores)
    for label, a, b in zip(placed, bounds[:-1], bounds[1:]):
        for position in range(a, b):
            out[order[position]] = label
    return out, fallback


def all_methods(scores, labels, U, L):
    """{method: (grades in input order, N, Ω′, grades taken from the top, passes θ <= Θ)}, and the method M-CPD takes"""
    r = K.grade(scores, labels, U, L)
    out = {"ours": (list(r.score_labels), r.N, r.evaluation.omega_prime, False, True)}
    winner, best, results = B.m_cpd(scores, len(labels), U, L)
    for name, e in results.items():
        letters, fallback = letters_of(scores, e.cuts, labels, U, L)
        out[name] = (letters, e.N, e.omega_prime, fallback, len(labels) - e.N <= e.Theta)
    out["M-CPD"] = out[winner]
    return out, winner, r.n_tied


def per_grade(letters, labels):
    return "/".join(str(sum(1 for x in letters if x == g)) for g in labels)


def part_main():
    for title, column, drop in (("G3", "G3", False), ("G1", "G1", False), ("G2", "G2", False), ("G3 without zeros", "G3", True)):
        print(f"\n{title}\n| class | grades | students | distinct | ours N; Ω′; tied | WGF-CPD | K-CPD | PAM-CPD | M-CPD takes "
              f"| students per grade: ours | M-CPD |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for name, v in classes(column, drop).items():
            for labels in (G5, G8):
                m, winner, tied = all_methods(v, labels, U, L)
                cells = [f"{m[k][1]}; {m[k][2]:.4f}" + ("" if m[k][4] else " (θ > Θ)") for k in ("WGF-CPD", "K-CPD", "PAM-CPD")]
                broken = m["M-CPD"][4] and round(m["ours"][2], 12) < round(m["M-CPD"][2], 12)
                print(f"| {name} | {len(labels)} | {len(v)} | {len(set(v))} | {m['ours'][1]}; {m['ours'][2]:.4f}; {tied} | "
                      + " | ".join(cells) + f" | {winner} | {per_grade(m['ours'][0], labels)} | {per_grade(m['M-CPD'][0], labels)} |"
                      + ("  <-- ours below an M-CPD result that passes θ <= Θ" if broken else ""), flush=True)


def part_bounds():
    print("| class | grades | method | declared (20, 0) | U = highest score | L = lowest score | both |\n|---|---|---|---|---|---|---|")
    for name, v in classes().items():
        for labels in (G5, G8):
            base = all_methods(v, labels, U, L)[0]
            runs = [all_methods(v, labels, U2, L2)[0] for U2, L2 in ((U, L), (max(v), L), (U, min(v)), (max(v), min(v)))]
            for m in ("ours", "M-CPD"):
                print(f"| {name} (highest {max(v)}, lowest {min(v)}) | {len(labels)} | {m} | " + " | ".join(
                    f"{now[m][1]}; {now[m][2]:.4f}; {sum(a != b for a, b in zip(now[m][0], base[m][0]))}" for now in runs) + " |", flush=True)


_job = {}


def _init(scores, labels, step, digits):
    _job.update(scores=scores, labels=labels, step=step, digits=digits, base=all_methods(scores, labels, U, L)[0])


def _trial(task):
    i, sign = task; j = _job; s = list(j["scores"])
    s[i] = round(min(U, max(L, s[i] + sign * j["step"])), j["digits"])
    if s[i] == j["scores"][i]:
        return None
    now = all_methods(s, j["labels"], U, L)[0]; out = {}
    for m in METHODS:
        base = j["base"][m]
        others = sum(1 for p in range(len(s)) if p != i and now[m][0][p] != base[0][p])
        out[m] = (others, now[m][1] != base[1], now[m][3])
    return out


def part_stability(procs):
    print("others whose grade changed: mean / most; trials with none; trials where the number of grades changed; "
          "[trials with grades taken from the top]\n| class, grades (step, trials) | ours | WGF-CPD | K-CPD | PAM-CPD | M-CPD |\n|---|---|---|---|---|---|")
    for name, v in classes().items():
        for labels in (G5, G8):
            decimals = build_grid(v, U, L).decimals; unit = 10.0 ** -decimals
            step = max(unit, round((U - L) / 100 / unit) * unit)
            tasks = [(i, sign) for i in range(len(v)) for sign in (+1, -1)]
            with Pool(procs, initializer=_init, initargs=(v, labels, step, decimals + 2)) as pool:
                results = [r for r in pool.map(_trial, tasks, chunksize=4) if r is not None]
            cells = []
            for m in METHODS:
                a = [r[m][0] for r in results]
                cells.append(f"{statistics.mean(a):.2f} / {max(a)}; {sum(x == 0 for x in a)}; {sum(r[m][1] for r in results)} "
                             f"[{sum(r[m][2] for r in results)}]")
            print(f"| {name}, {len(labels)} ({step:g}, {len(results)}) | " + " | ".join(cells) + " |", flush=True)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    part = sys.argv[1]
    if part == "main":
        part_main()
    elif part == "bounds":
        part_bounds()
    elif part == "stability":
        part_stability(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
