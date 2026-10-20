"""The UCI reader of experiments/read_uci.py against docs/analysis/15 sections 3.1 and 3.4.

The expected numbers are written out here rather than read from the data, so a
change in the reader that alters which students end up in a class fails.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "experiments"))

import read_uci
from read_uci import load_class, load_classes

# docs/analysis/15 section 3.1, confirmed against the files on 2026-10-05.
NAMES = ["mat-GP", "mat-MS", "por-GP", "por-MS"]
STUDENTS = {"mat-GP": 349, "mat-MS": 46, "por-GP": 423, "por-MS": 226}
G3_ZEROS = {"mat-GP": 34, "mat-MS": 4, "por-GP": 1, "por-MS": 14}
# Section 3.4, the supplementary table with the zeros dropped.
WITHOUT_ZEROS = {"mat-GP": 315, "mat-MS": 42, "por-GP": 422, "por-MS": 212}
# Distinct G3 values, section 3.1.
DISTINCT_G3 = {"mat-GP": 18, "mat-MS": 14, "por-GP": 17, "por-MS": 15}


def test_the_four_classes_are_present_in_order():
    assert [c.name for c in load_classes()] == NAMES


def test_number_of_students_per_class():
    assert {c.name: c.n for c in load_classes()} == STUDENTS


@pytest.mark.parametrize("column", ["G1", "G2", "G3"])
def test_every_column_has_the_same_students(column):
    """G1, G2 and G3 come from the same rows, so the class sizes never change."""
    assert {c.name: c.n for c in load_classes(column)} == STUDENTS


def test_number_of_students_scoring_zero_in_G3():
    counts = {c.name: sum(1 for s in c.scores if s == 0) for c in load_classes("G3")}
    assert counts == G3_ZEROS


def test_dropping_the_zeros_leaves_the_expected_students():
    classes = load_classes("G3", drop_zeros=True)
    assert {c.name: c.n for c in classes} == WITHOUT_ZEROS
    assert {c.name: c.dropped_zeros for c in classes} == G3_ZEROS
    assert all(0 not in c.scores for c in classes)


def test_distinct_scores_in_G3():
    counts = {c.name: len(set(c.scores)) for c in load_classes("G3")}
    assert counts == DISTINCT_G3


@pytest.mark.parametrize("column", ["G1", "G2", "G3"])
def test_every_score_is_within_the_bounds(column):
    for c in load_classes(column):
        assert c.U == 20 and c.L == 0
        assert all(c.L <= s <= c.U for s in c.scores)


def test_scores_are_whole_numbers():
    """The files quote G1 and G2 as text; they must still read as whole numbers."""
    for column in ("G1", "G2", "G3"):
        for c in load_classes(column):
            assert all(float(s).is_integer() for s in c.scores)


def test_load_class_by_name():
    c = load_class("por-GP")
    assert c.name == "por-GP" and c.n == STUDENTS["por-GP"]
    assert c.subject == "por" and c.school == "GP" and c.column == "G3"


def test_unknown_names_and_columns_are_refused():
    with pytest.raises(ValueError):
        load_class("mat-XX")
    with pytest.raises(ValueError):
        load_classes("G4")


def test_the_two_files_have_the_documented_number_of_rows():
    assert len(read_uci._read("student-mat.csv")) == 395
    assert len(read_uci._read("student-por.csv")) == 649
