"""Classes and scores from the Open University dataset (docs/analysis/15 section 3.2).

One class is a module presentation (code_module, code_presentation) whose
assessments that are not exams carry weights summing to exactly 100; the others
are left out and reported. A student's score is

    sum over the assessments that are not exams of weight x score / 100

counting an assessment with no record, or with an empty score, as 0, over the
students of that presentation whose final result is not Withdrawn. The sum is
built in exact decimal arithmetic and only then rounded half up, to one decimal
place by default or to whole numbers for the supplementary table. U = 100,
L = 0, and class names look like AAA-2013J.

Rows marked is_banked are used like any other. A repeated (assessment, student)
pair, a student repeated within one presentation, a record pointing at an
assessment that is not listed, or a score outside 0-100 raises an error rather
than being resolved here.

Not part of the omega_ckmeans package: this only reads data, it grades nothing.

    from read_open_university import load_classes
    for c in load_classes():                       # one decimal place
        print(c.name, len(c.scores), min(c.scores), max(c.scores))
"""

from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FOLDER = os.path.join(ROOT, "data", "public", "open_university_learning_analytics")

U = 100.0
L = 0.0
EXAM = "Exam"
WITHDRAWN = "Withdrawn"


@dataclass(frozen=True)
class Class:
    """One module presentation: its name, its scores and the bounds."""
    name: str                   # "AAA-2013J"
    module: str                 # "AAA"
    presentation: str           # "2013J"
    scores: tuple               # floats, in the order studentInfo lists the students
    U: float
    L: float
    decimals: int               # places the scores were rounded to

    @property
    def n(self):
        return len(self.scores)


def _read(name):
    with open(os.path.join(FOLDER, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def round_half_up(value, decimals):
    """`value` rounded half up to `decimals` places; `value` must be a Decimal."""
    return value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


def _weight(text):
    """An assessment's weight; an empty weight counts as 0."""
    return Decimal(text.strip() or "0")


def _load_tables():
    courses = _read("courses.csv")
    assessments = _read("assessments.csv")
    info = _read("studentInfo.csv")
    records = _read("studentAssessment.csv")

    class_of = {}                                   # assessment -> class
    by_class = defaultdict(list)
    for a in assessments:
        key = (a["code_module"], a["code_presentation"])
        class_of[a["id_assessment"]] = key
        by_class[key].append(a)

    score_of = {}                                   # (assessment, student) -> text
    for r in records:
        key = (r["id_assessment"], r["id_student"])
        if r["id_assessment"] not in class_of:
            raise ValueError(f"record points at assessment {r['id_assessment']}, "
                             "which is not in assessments.csv")
        if key in score_of:
            raise ValueError(f"two records for assessment {key[0]} and student {key[1]}")
        text = r["score"].strip()
        if text and not 0 <= Decimal(text) <= 100:
            raise ValueError(f"score {text} is outside 0-100")
        score_of[key] = text

    students = defaultdict(list)
    for s in info:
        students[(s["code_module"], s["code_presentation"])].append(s)
    for key, rows in students.items():
        repeated = [sid for sid, c in Counter(s["id_student"] for s in rows).items() if c > 1]
        if repeated:
            raise ValueError(f"student {repeated[0]} appears twice in "
                             f"{key[0]}-{key[1]}")
    return courses, by_class, class_of, score_of, students


def _totals(items, members, score_of, decimals):
    """Rounded score of every student of one class, in the order they are listed."""
    not_exam = [a["id_assessment"] for a in items if a["assessment_type"] != EXAM]
    weights = {a["id_assessment"]: _weight(a["weight"]) for a in items}
    out = []
    for s in members:
        sid = s["id_student"]
        total = Decimal(0)
        for a in not_exam:
            text = score_of.get((a, sid))
            if text:                                # missing record or empty score: 0
                total += weights[a] * Decimal(text)
        out.append(float(round_half_up(total / 100, decimals)))
    return out


def load_classes(decimals=1):
    """Every class whose non-exam weights sum to exactly 100, by module then presentation.

    decimals : 1 for the main table, 0 for the supplementary one. Either way the
               rounding is applied once, to the exact sum.
    """
    if decimals not in (0, 1, 2):
        raise ValueError("decimals must be 0, 1 or 2")
    courses, by_class, class_of, score_of, students = _load_tables()
    out = []
    for c in sorted(courses, key=lambda c: (c["code_module"], c["code_presentation"])):
        key = (c["code_module"], c["code_presentation"])
        items = sorted(by_class.get(key, []), key=lambda a: int(a["id_assessment"]))
        total_weight = sum((_weight(a["weight"]) for a in items
                            if a["assessment_type"] != EXAM), Decimal(0))
        if total_weight != 100:
            continue
        members = [s for s in students.get(key, []) if s["final_result"] != WITHDRAWN]
        scores = _totals(items, members, score_of, decimals)
        if not scores:
            continue
        if not all(L <= s <= U for s in scores):
            raise ValueError(f"{key[0]}-{key[1]} has a score outside [{L:g}, {U:g}]")
        out.append(Class(name=f"{key[0]}-{key[1]}", module=key[0], presentation=key[1],
                         scores=tuple(scores), U=U, L=L, decimals=decimals))
    return out


def skipped_classes():
    """The classes left out, as (name, sum of the weights that are not exams)."""
    courses, by_class, _, _, _ = _load_tables()
    out = []
    for c in sorted(courses, key=lambda c: (c["code_module"], c["code_presentation"])):
        key = (c["code_module"], c["code_presentation"])
        total = sum((_weight(a["weight"]) for a in by_class.get(key, [])
                     if a["assessment_type"] != EXAM), Decimal(0))
        if total != 100:
            out.append((f"{key[0]}-{key[1]}", total))
    return out


def load_class(name, decimals=1):
    """One class by name, e.g. "BBB-2013J"."""
    for c in load_classes(decimals):
        if c.name == name:
            return c
    raise ValueError(f"no class named {name!r}")


if __name__ == "__main__":
    for d in (1, 0):
        print(f"--- rounded to {d} decimal place(s) ---")
        for c in load_classes(d):
            print(f"{c.name:12} n={c.n:5}  [{min(c.scores):g}, {max(c.scores):g}]  "
                  f"distinct={len(set(c.scores))}")
    print("left out:", ", ".join(f"{n} (weights sum to {w})" for n, w in skipped_classes()))
