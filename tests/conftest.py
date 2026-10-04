"""Shared fixtures and data for the omega_ckmeans tests. Run from the repository root."""

import csv
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(__file__))
DATA = os.path.join(ROOT, "data", "cpd_paper")

# Table 3 of the CPD paper (30 scores, |L| = 5, U = 100, L = 0).
TABLE3 = [82, 80, 76, 75, 72, 70, 69, 69, 68, 68, 67, 65, 65, 62, 61, 59, 58,
          57, 57, 57, 56, 56, 55, 54, 53, 52, 52, 51, 50, 50]
GRADES8 = ["A", "B+", "B", "C+", "C", "D+", "D", "F"]


def cuts_from_labels(labels):
    """Start-of-new-group positions of a per-score label column."""
    return tuple(i for i in range(1, len(labels)) if labels[i] != labels[i - 1])


def load_paper_data():
    """The four datasets of Tables 4-7 of the CPD paper: scores and each method's grades."""
    with open(os.path.join(DATA, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    out = {}
    for name, m in meta.items():
        with open(os.path.join(DATA, name + ".csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        out[name] = dict(
            scores=[float(r["score"]) for r in rows], labels=m["labels"], U=m["U"], L=m["L"],
            printed={method: [r[method] for r in rows] for method in m["reported"]})
    return out


def load_real_data(column="grade_iter2"):
    """The 139 real scores with one round of WGF-CPD done by hand in a spreadsheet
    (grade_iter1: eight grades, grade_iter2: seven)."""
    with open(os.path.join(ROOT, "data", "wgp_manual.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [float(r["score"]) for r in rows], [r[column] for r in rows]


@pytest.fixture(scope="session")
def paper_data():
    return load_paper_data()


@pytest.fixture(scope="session")
def real_scores():
    return load_real_data()[0]
