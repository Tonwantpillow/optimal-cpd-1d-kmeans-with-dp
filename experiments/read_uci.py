"""Classes and scores from the UCI Student Performance dataset (docs/analysis/15 section 3.1).

One class is a subject and a school: mat-GP, mat-MS, por-GP, por-MS. The score
column is G1, G2 or G3 (whole numbers 0-20, so U = 20 and L = 0), and the
students who scored 0 can be dropped.

Not part of the omega_ckmeans package: this only reads data, it grades nothing.

    from read_uci import load_classes
    for c in load_classes():                       # G3, zeros kept
        print(c.name, len(c.scores), c.U, c.L)
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FOLDER = os.path.join(ROOT, "data", "public", "uci_student_performance")

# subject -> (name used in class names, file)
SUBJECTS = {"mat": ("mat", "student-mat.csv"), "por": ("por", "student-por.csv")}
SCHOOLS = ("GP", "MS")
COLUMNS = ("G1", "G2", "G3")

U = 20.0
L = 0.0


@dataclass(frozen=True)
class Class:
    """One class: its name, its scores and the bounds of the measurement."""
    name: str                   # "mat-GP"
    subject: str                # "mat"
    school: str                 # "GP"
    column: str                 # "G1", "G2" or "G3"
    scores: tuple               # floats, in the order the file lists them
    U: float
    L: float
    dropped_zeros: int          # students removed because they scored 0

    @property
    def n(self):
        return len(self.scores)


def _read(file):
    """Rows of one file; the dataset uses semicolons and quotes some numbers."""
    with open(os.path.join(FOLDER, file), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def load_classes(column="G3", drop_zeros=False):
    """The four classes, in the order mat-GP, mat-MS, por-GP, por-MS.

    column     : "G1", "G2" or "G3"
    drop_zeros : leave out the students whose score in that column is 0
    """
    if column not in COLUMNS:
        raise ValueError(f"column must be one of {', '.join(COLUMNS)}")
    out = []
    for subject, (short, file) in SUBJECTS.items():
        rows = _read(file)
        for school in SCHOOLS:
            values = [int(r[column]) for r in rows if r["school"] == school]
            zeros = sum(1 for v in values if v == 0)
            if drop_zeros:
                values = [v for v in values if v != 0]
            if not values:
                raise ValueError(f"{short}-{school} has no scores in {column}")
            if not all(L <= v <= U for v in values):
                raise ValueError(f"{short}-{school} has a score outside [{L:g}, {U:g}]")
            out.append(Class(name=f"{short}-{school}", subject=short, school=school,
                             column=column, scores=tuple(float(v) for v in values),
                             U=U, L=L, dropped_zeros=zeros if drop_zeros else 0))
    return out


def load_class(name, column="G3", drop_zeros=False):
    """One class by name, e.g. "por-GP"."""
    for c in load_classes(column, drop_zeros):
        if c.name == name:
            return c
    raise ValueError(f"no class named {name!r}")


if __name__ == "__main__":
    for col in COLUMNS:
        for drop in (False, True):
            tag = f"{col}, zeros dropped" if drop else col
            for c in load_classes(col, drop):
                print(f"{c.name:8} {tag:18} n={c.n:4}  "
                      f"[{min(c.scores):g}, {max(c.scores):g}]  dropped={c.dropped_zeros}")
