"""Prototype behind docs/analysis/17: the package with (Ω′, Ω3) compared exactly instead of after rounding
to 12 decimals. Nothing in the package is edited: two names in omega_ckmeans._search are replaced while a
`with exact_keys():` block runs.
Run from the repository root:  python docs/analysis/proto/exact_key_proto.py <part>
  selftest          the exact comparison against 60-digit decimal arithmetic on random pairs
  counterexample    the input of docs/analysis/17 section 2: package, written rule (rounded), exact variant
  compare [quick]   package against the exact variant on the six main datasets, the generated suites of the
                    core tier (int, int12, dec1; 810 datasets) and the four UCI classes: number of results
                    that differ in (N, cuts, n_tied, decided_by)

Ω′ = a / (1 + √v) with a = Ω1·Ω2 and v the sample variance of the widths in score units, both rational.
"""
import _paths, os, random, sys
from decimal import Decimal, getcontext
from fractions import Fraction

import omega_ckmeans as K
from omega_ckmeans import _search


def _sign(x):
    return (x > 0) - (x < 0)


def cmp_ratio(a1, v1, a2, v2):
    """Sign of a1 / (1 + √v1) − a2 / (1 + √v2); a ≥ 0 and v ≥ 0 are Fractions."""
    # same sign as X + Y with X = a1 − a2 and Y = a1 √v2 − a2 √v1
    X = a1 - a2
    sy = _sign(a1 * a1 * v2 - a2 * a2 * v1)
    sx = _sign(X)
    if sx == 0 or sy == 0 or sx == sy:
        return sx if sx != 0 else sy
    # opposite signs: compare X² with Y² = a1² v2 + a2² v1 − 2 a1 a2 √(v1 v2)
    Z = X * X - a1 * a1 * v2 - a2 * a2 * v1            # X² − Y² = Z + W,  W = 2 a1 a2 √(v1 v2) ≥ 0
    W2 = 4 * a1 * a1 * a2 * a2 * v1 * v2
    if Z >= 0:
        bigger_x = 1 if (Z > 0 or W2 > 0) else 0
    else:
        bigger_x = _sign(W2 - Z * Z)
    return sx * bigger_x                                  # |X| > |Y|: the sign of X; else the sign of Y = −sx


class ExactKey:
    """(Ω′, Ω3) ordered exactly. key[0] and key[1] give the rounded floats for reports."""
    __slots__ = ("a", "v", "shown")

    def __init__(self, a, v, shown):
        self.a, self.v, self.shown = a, v, shown

    def _cmp(self, other):
        first = cmp_ratio(self.a, self.v, other.a, other.v)
        return first if first else _sign(other.v - self.v)   # larger Ω3 is smaller v

    def __eq__(self, other): return self._cmp(other) == 0
    def __lt__(self, other): return self._cmp(other) < 0
    def __gt__(self, other): return self._cmp(other) > 0
    def __le__(self, other): return self._cmp(other) <= 0
    def __ge__(self, other): return self._cmp(other) >= 0
    def __getitem__(self, i): return self.shown[i]
    __hash__ = None


def _exact_terms(n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps, Theta, d_min, d_max, scale):
    theta = num_labels - n_groups
    o1 = min(max(1 - Fraction(abs(Theta - theta), Theta), Fraction(0)), Fraction(1)) if Theta >= 1 else Fraction(1)
    if n_groups >= 3 and d_max != d_min:
        o2 = min(max(Fraction(sum_cut_gaps - d_min, d_max - d_min), Fraction(0)), Fraction(1))
    else:
        o2 = Fraction(1)
    v = Fraction(n_groups * sum_sq_widths - sum_widths * sum_widths,
                 n_groups * (n_groups - 1) * scale * scale) if n_groups >= 2 else Fraction(0)
    shown = _ORIGINAL["key"](*_ORIGINAL["terms"](n_groups, num_labels, sum_widths, sum_sq_widths, sum_cut_gaps,
                                                Theta, d_min, d_max, scale)[:3])
    return o1, o2, (v, shown), None


def _exact_key(o1, o2, carried):
    v, shown = carried
    return ExactKey(o1 * o2, v, shown)


_ORIGINAL = {"terms": _search.omega_terms, "key": _search._key}


class exact_keys:
    """`with exact_keys():` — the package compares exactly inside the block."""

    def __enter__(self):
        _search.omega_terms, _search._key = _exact_terms, _exact_key

    def __exit__(self, *error):
        _search.omega_terms, _search._key = _ORIGINAL["terms"], _ORIGINAL["key"]


def outcome(scores, labels, U, L):
    r = K.grade(scores, labels, U, L)
    return (r.status, r.N, r.cuts, r.n_tied, r.decided_by) if r.status == "ok" else (r.status,)


def part_selftest(pairs=200000):
    getcontext().prec = 60
    rng = random.Random(3); wrong = equal = 0

    def value(a, v):
        return Decimal(a.numerator) / Decimal(a.denominator) / (1 + (Decimal(v.numerator) / Decimal(v.denominator)).sqrt())

    def draw():
        a = Fraction(rng.randint(0, 12), rng.randint(1, 12)); a = min(a, Fraction(1))
        return a, Fraction(rng.randint(0, 400), rng.randint(1, 60))
    for i in range(pairs):
        (a1, v1), (a2, v2) = draw(), draw()
        if i % 5 == 0:                                   # near ties: the same value written two ways, then nudged
            a2, v2 = a1, v1 + Fraction(rng.choice((0, 1, -1)), 10 ** rng.randint(6, 18))
            v2 = max(v2, Fraction(0))
        got = cmp_ratio(a1, v1, a2, v2); d = value(a1, v1) - value(a2, v2)
        want = 0 if (a1 == a2 and v1 == v2) or (a1 == 0 and a2 == 0) else _sign(d)
        if want == 0 and not ((a1 == a2 and v1 == v2) or (a1 == 0 and a2 == 0)):
            want = got                                   # 60 digits cannot separate them: not counted
        equal += got == 0; wrong += got != want
    print(f"pairs {pairs}; exact comparison differs from 60-digit arithmetic: {wrong}; pairs found equal: {equal}")


def part_counterexample():
    sys.path.insert(0, "tests"); import exhaustive
    v = [96.0, 50.0] + [4.0002] * 10 + [4.0001] * 10 + [4.0, 3.9999]; labels = ["A", "B", "C"]
    print("package:                ", outcome(v, labels, 100, 0))
    old = exhaustive.SCALE; exhaustive.SCALE = 10000
    try:
        b = exhaustive.best_overall(v, 3, 100, 0)
    finally:
        exhaustive.SCALE = old
    print("written rule (rounded): ", ("ok", len(b["cuts"]) + 1, b["cuts"], b["n_tied"], b["decided_by"]))
    with exact_keys():
        print("exact variant:          ", outcome(v, labels, 100, 0))


def part_compare(quick):
    import csv
    sys.path.insert(0, "experiments"); sys.path.insert(0, "tests")
    import core_tables
    from audit_tie_and_letters import suite
    cases = []
    for name, d in core_tables.load_datasets().items():
        cases.append(("main " + name, d["scores"], d["labels"], d["U"], d["L"]))
    for name in ("int", "int12", "dec1"):
        for seed, n, kind, num_labels, scores in suite(name):
            if quick and seed % 5:
                continue
            cases.append((f"{name} {seed} {n} {kind} {num_labels}", scores, core_tables.labels_for(num_labels), 100, 0))
    folder = os.path.join("data", "public", "uci_student_performance")
    if os.path.isdir(folder):
        for subject, file in (("mat", "student-mat.csv"), ("por", "student-por.csv")):
            with open(os.path.join(folder, file), encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f, delimiter=";"))
            for school in ("GP", "MS"):
                for column in ("G1", "G2", "G3"):
                    v = [int(r[column]) for r in rows if r["school"] == school]
                    for labels in (list("ABCDF"), ["A", "B+", "B", "C+", "C", "D+", "D", "F"]):
                        cases.append((f"uci {subject}-{school} {column} {len(labels)}", v, labels, 20, 0))
    different = 0
    for i, (name, scores, labels, U, L) in enumerate(cases):
        a = outcome(scores, labels, U, L)
        with exact_keys():
            b = outcome(scores, labels, U, L)
        if a != b:
            different += 1; print("DIFFERENT", name, a, b, flush=True)
        if (i + 1) % 100 == 0:
            print(f"  {i + 1} of {len(cases)} done, different so far {different}", flush=True)
    print(f"cases {len(cases)}; results that differ between the package and the exact variant: {different}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    part = sys.argv[1]
    if part == "selftest":
        part_selftest()
    elif part == "counterexample":
        part_counterexample()
    elif part == "compare":
        part_compare(len(sys.argv) > 2 and sys.argv[2] == "quick")
