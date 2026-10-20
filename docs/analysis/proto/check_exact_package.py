"""The package (exact comparison, from commit ec3a17d) against the independent exact reference
proof_review/ref.py, which lists every partition. Behind docs/analysis/13 section 8 and 20 section 2.1.
Run from the repository root:  python docs/analysis/proto/check_exact_package.py <part>
  small           the 898 usable small sets of audit_tie_and_letters.small_sets (2 sets have a score outside [L, U])
  random [n]      n random sets (default 1500) with 3 or 4 decimals in a narrow range (wide ranges at 4 decimals
                  need several GB of memory, docs/analysis/13 section 7)
  counterexample  the input of docs/analysis/17 section 2
"""
import _paths, os, random, sys
sys.path.insert(0, os.path.join(_paths.PROTO, "proof_review"))
import omega_ckmeans as K
from omega_ckmeans._grid import build_grid
import ref as R


def outcome(v, labels, U, L):
    r = K.grade(v, labels, U, L)
    return (r.status, r.N, r.cuts, r.n_tied, r.decided_by) if r.status == "ok" else (r.status,)


def reference(v, num_labels, U, L):
    g = build_grid(v, U, L)
    inst = R.Inst(g.xs, g.upper, g.lower, g.scale)
    if num_labels > 2 * inst.nd + 1:
        return ("cannot_grade",)
    records = []
    for N in range(1, min(num_labels, inst.nd) + 1):
        records += R.records_for(inst, N, num_labels, True)
    win, n_tied, n_low = R.best_exact(records)
    return ("ok", len(win[3]) + 1, tuple(win[3]), n_tied,
            "unique" if n_tied == 1 else ("withinss" if n_low == 1 else "cut_position"))


def labels_of(n):
    return [f"G{i}" for i in range(1, n + 1)]


def part_small():
    from audit_tie_and_letters import small_sets
    n = bad = 0
    for v, k, U, L in small_sets():
        if max(v) > U or min(v) < L:
            continue
        n += 1
        a, b = outcome(v, labels_of(k), U, L), reference(v, k, U, L)
        if a != b:
            bad += 1; print("DIFFERENT", v, k, U, L, a, b, flush=True)
    print(f"small sets {n}; package and exact reference differ {bad}")


def part_random(count):
    rng = random.Random(2026); bad = 0
    for _ in range(count):
        d = rng.choice([3, 4]); m = rng.randint(2, 10); unit = 10 ** -d
        span = rng.choice([1, 5, 20] if d == 3 else [1, 2, 5])
        base = rng.uniform(0, 100 - span)
        v = [round(base + rng.randint(0, int(span / unit)) * unit, d) for _ in range(m)]
        if rng.random() < 0.3:
            v += [rng.choice(v) for _ in range(rng.randint(1, 3))]
        k = rng.randint(2, 8)
        a, b = outcome(v, labels_of(k), 100, 0), reference(v, k, 100, 0)
        if a != b:
            bad += 1; print("DIFFERENT", v, k, a, b, flush=True)
    print(f"random sets {count} (3-4 decimals); package and exact reference differ {bad}")


def part_counterexample():
    v = [96.0, 50.0] + [4.0002] * 10 + [4.0001] * 10 + [4.0, 3.9999]
    print("package:  ", outcome(v, ["A", "B", "C"], 100, 0))
    print("reference:", reference(v, 3, 100, 0))


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "small":
        part_small()
    elif part == "random":
        part_random(int(sys.argv[2]) if len(sys.argv) > 2 else 1500)
    elif part == "counterexample":
        part_counterexample()
