"""Checks behind docs/analysis/18 (analysis of the proposal in 17 section 3: compare Ω′ exactly).
Run from the repository root:  python docs/analysis/proto/exact_option_checks.py <part>
  small      the 900 small sets of audit_tie_and_letters.small_sets (the sets in which 08 section 2.5 found
             mathematically equal Ω′ that the machine computes 1e-16 apart): the package, the exact variant
             of exact_key_proto.py and the exact reference proof_review/ref.py (every partition, no rounding)
  equal      in the same small sets, pairs of partitions whose Ω′ is mathematically equal: are their floats
             apart, and does the exact comparison call them equal
  baselines  the re-written WGF-CPD, K-CPD, PAM-CPD and M-CPD: which round and which method are chosen when
             Ω′ is compared exactly instead of after rounding to 12 decimals; six main datasets, the 810
             generated datasets of the core tier and 24 UCI cases
  time       one generated class of 1,000 students with 2 decimals: the package and the exact variant
"""
import _paths, csv, os, random, sys, time
sys.path.insert(0, os.path.join(_paths.PROTO, "proof_review"))
sys.path.insert(0, "experiments")

import omega_ckmeans as K
from omega_ckmeans import baselines as B
from omega_ckmeans._grid import build_grid
import exact_key_proto as E
import ref as R


def labels_of(n):
    return [f"G{i}" for i in range(1, n + 1)]


def reference(scores, num_labels, U, L):
    """The complete rule with exact comparison, by listing every partition."""
    g = build_grid(scores, U, L)
    inst = R.Inst(g.xs, g.upper, g.lower, g.scale)
    if num_labels > 2 * inst.nd + 1:
        return ("cannot_grade",)
    records = []
    for N in range(1, min(num_labels, inst.nd) + 1):
        records += R.records_for(inst, N, num_labels, True)
    win, n_tied, n_low = R.best_exact(records)
    decided = "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position")
    return ("ok", len(win[3]) + 1, tuple(win[3]), n_tied, decided)


def part_small():
    from audit_tie_and_letters import small_sets
    n = cases = pkg_vs_exact = exact_vs_ref = pkg_vs_ref = cross_n = 0
    skipped = 0
    for v, num_labels, U, L in small_sets():
        if max(v) > U or min(v) < L:                    # the generator sometimes draws U below the top score
            skipped += 1
            continue
        n += 1
        labels = labels_of(num_labels)
        a = E.outcome(v, labels, U, L)
        with E.exact_keys():
            b = E.outcome(v, labels, U, L)
        c = reference(v, num_labels, U, L)
        pkg_vs_exact += a != b; exact_vs_ref += b != c; pkg_vs_ref += a != c
        if a != b or b != c:
            print("DIFFERENT", v, num_labels, U, L, a, b, c, flush=True)
        if c[0] == "ok" and c[3] > 1:
            r = K.grade(v, labels, U, L)
            Ns = {row["N"] for row in r.per_n if row["allowed"] and row["omega_prime"] == r.per_n[r.N - 1]["omega_prime"]}
            cross_n += len(Ns) > 1
    print(f"skipped (a score outside [L, U]) {skipped}")
    print(f"sets {n}; package vs exact variant differ {pkg_vs_exact}; exact variant vs exact reference differ "
          f"{exact_vs_ref}; package vs exact reference differ {pkg_vs_ref}; sets whose best Ω′ is reached at more "
          f"than one number of groups (rounded) {cross_n}")


def exact_value(grid, cuts, num_labels):
    """(A, var) of Ω′ = A / (1 + √var), exactly, for a partition given by its cuts."""
    inst = R.Inst(grid.xs, grid.upper, grid.lower, grid.scale)
    prefix = [inst.starts.index(c) for c in cuts]
    d = R.describe(inst, prefix)
    return R.omega1(d["Theta"], num_labels - d["N"]) * d["o2"], d["var"]


def exact_choice(grid, results, num_labels):
    """Index of the first result with the highest Ω′, compared exactly."""
    values = [exact_value(grid, r.cuts, num_labels) for r in results]
    best = 0
    for i in range(1, len(values)):
        if R.cmp_omega(*values[i], *values[best]) > 0:
            best = i
    return best


def cases():
    import core_tables
    from audit_tie_and_letters import suite
    for name, d in core_tables.load_main_datasets().items():
        yield "main " + name, d["scores"], len(d["labels"]), d["U"], d["L"]
    for name in ("int", "int12", "dec1"):
        for seed, n, kind, num_labels, scores in suite(name):
            yield f"{name} {seed} {n} {kind} {num_labels}", list(scores), num_labels, 100, 0
    folder = os.path.join("data", "public", "uci_student_performance")
    for subject, file in (("mat", "student-mat.csv"), ("por", "student-por.csv")):
        with open(os.path.join(folder, file), encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
        for school in ("GP", "MS"):
            for column in ("G1", "G2", "G3"):
                v = [int(r[column]) for r in rows if r["school"] == school]
                for num_labels in (5, 8):
                    yield f"uci {subject}-{school} {column} {num_labels}", v, num_labels, 20, 0


def part_baselines():
    n = round_diff = method_diff = 0
    for name, scores, num_labels, U, L in cases():
        n += 1
        grid = build_grid(scores, U, L)
        chosen = {}
        for method in B.METHODS:
            picked, tried = B.cpd_loop(scores, num_labels, U, L, method)
            j = exact_choice(grid, tried, num_labels)
            if tried[j].cuts != picked.cuts:
                round_diff += 1; print("ROUND", name, method, picked.cuts, tried[j].cuts, flush=True)
            chosen[method] = tried[j]
        winner = B.m_cpd(scores, num_labels, U, L)[0]
        order = list(B.METHODS)
        j = exact_choice(grid, [chosen[m] for m in order], num_labels)
        if order[j] != winner:
            method_diff += 1; print("METHOD", name, winner, order[j], flush=True)
    print(f"cases {n}; loop rounds chosen differently {round_diff}; M-CPD method chosen differently {method_diff}")


def part_time():
    rng = random.Random(1)
    v = [min(100.0, max(0.0, round(rng.gauss(65, 15), 2))) for _ in range(1000)]
    G8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]
    t = time.perf_counter(); a = E.outcome(v, G8, 100, 0); ta = time.perf_counter() - t
    with E.exact_keys():
        t = time.perf_counter(); b = E.outcome(v, G8, 100, 0); tb = time.perf_counter() - t
    print(f"1,000 students, 2 decimals, {len(set(v))} distinct: package {ta:.1f} s, exact variant {tb:.1f} s, same result {a == b}")


def part_equal():
    """Pairs of partitions of the same small set whose Ω′ is mathematically equal but computed differently:
    how far apart the package's floats are, and whether both exact comparisons call them equal."""
    from itertools import combinations
    from audit_tie_and_letters import small_sets
    from omega_ckmeans import evaluate_partition
    pairs = float_apart = cross_n = disagree = 0
    worst = 0.0
    for v, num_labels, U, L in small_sets():
        if max(v) > U or min(v) < L:
            continue
        g = build_grid(v, U, L)
        inst = R.Inst(g.xs, g.upper, g.lower, g.scale)
        rows = []
        for N in range(1, min(num_labels, inst.nd) + 1):
            for prefix in inst.prefixes(N):
                d = R.describe(inst, prefix)
                A = R.omega1(d["Theta"], num_labels - N) * d["o2"]
                if A == 0:
                    continue                             # Ω′ = 0 is exactly 0 in floats too
                f = evaluate_partition(v, d["cuts"], num_labels, U, L).omega_prime
                rows.append((A, d["var"], N, f))
        rows.sort(key=lambda r: r[3])
        for (a1, v1, n1, f1), (a2, v2, n2, f2) in zip(rows, rows[1:]):   # neighbours in float order
            if abs(f1 - f2) > 1e-9 or R.cmp_omega(a1, v1, a2, v2) != 0:
                continue
            pairs += 1; cross_n += n1 != n2
            if f1 != f2:
                float_apart += 1; worst = max(worst, abs(f1 - f2))
            disagree += E.cmp_ratio(a1, v1, a2, v2) != 0
    print(f"neighbouring pairs with mathematically equal Ω′ (> 0): {pairs}, of which from different numbers of "
          f"groups {cross_n}; floats not equal {float_apart} (largest gap {worst:.2e}); "
          f"the comparison of exact_key_proto.py calls them unequal {disagree}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    {"small": part_small, "equal": part_equal, "baselines": part_baselines, "time": part_time}[sys.argv[1]]()
