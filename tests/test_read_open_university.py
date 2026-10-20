"""The Open University reader of experiments/read_open_university.py.

Checked against docs/analysis/15 section 3.2 and the exploration table of E1.
The expected numbers are written out here rather than read from the data, so a
change in the rule that moves a student or shifts a score fails.
"""

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "experiments"))

from read_open_university import (load_class, load_classes, round_half_up,
                                  skipped_classes)

# name -> (students, lowest score, highest score, distinct at 1 decimal)
# From the exploration table; the totals there are exact, these are rounded to
# one decimal place, which is what the main table uses.
EXPECTED = {
    "AAA-2013J": (323, 0.0, 91.0, 232),
    "AAA-2014J": (299, 0.0, 91.6, 221),
    "BBB-2013B": (1262, 0.0, 98.1, 573),
    "BBB-2013J": (1593, 0.0, 96.5, 631),
    "BBB-2014B": (1123, 0.0, 95.1, 556),
    "BBB-2014J": (1543, 0.0, 97.3, 561),
    "CCC-2014B": (1038, 0.0, 100.0, 563),
    "CCC-2014J": (1421, 0.0, 99.7, 710),
    "DDD-2013B": (871, 0.0, 96.8, 513),
    "DDD-2013J": (1257, 0.0, 96.9, 591),
    "DDD-2014B": (738, 0.0, 99.7, 485),
    "DDD-2014J": (1156, 0.0, 97.8, 422),
    "EEE-2013J": (809, 0.0, 99.7, 422),
    "EEE-2014B": (521, 0.0, 97.2, 321),
    "EEE-2014J": (882, 0.0, 99.6, 410),
    "FFF-2013B": (1203, 0.0, 99.3, 324),
    "FFF-2013J": (1608, 0.0, 98.0, 343),
    "FFF-2014B": (1038, 0.0, 97.3, 309),
    "FFF-2014J": (1510, 0.0, 97.5, 334),
}
# Distinct whole-number scores, for the supplementary table.
DISTINCT_WHOLE = {
    "AAA-2013J": 65, "AAA-2014J": 68, "BBB-2013B": 96, "BBB-2013J": 96,
    "BBB-2014B": 93, "BBB-2014J": 94, "CCC-2014B": 100, "CCC-2014J": 101,
    "DDD-2013B": 97, "DDD-2013J": 95, "DDD-2014B": 98, "DDD-2014J": 96,
    "EEE-2013J": 92, "EEE-2014B": 88, "EEE-2014J": 88, "FFF-2013B": 96,
    "FFF-2013J": 99, "FFF-2014B": 95, "FFF-2014J": 95,
}


@pytest.fixture(scope="module")
def classes():
    return load_classes()


def test_nineteen_classes_in_order(classes):
    assert [c.name for c in classes] == sorted(EXPECTED)


def test_the_three_classes_without_weights_are_left_out():
    """GGG gives every assessment that is not an exam a weight of 0."""
    skipped = skipped_classes()
    assert [name for name, _ in skipped] == ["GGG-2013J", "GGG-2014B", "GGG-2014J"]
    assert all(total == Decimal(0) for _, total in skipped)


def test_number_of_students_per_class(classes):
    got = {c.name: c.n for c in classes}
    assert got == {name: v[0] for name, v in EXPECTED.items()}


def test_lowest_and_highest_score_per_class(classes):
    for c in classes:
        students, low, high, _ = EXPECTED[c.name]
        assert min(c.scores) == low, c.name
        assert max(c.scores) == high, c.name


def test_distinct_scores_at_one_decimal(classes):
    got = {c.name: len(set(c.scores)) for c in classes}
    assert got == {name: v[3] for name, v in EXPECTED.items()}


def test_distinct_scores_as_whole_numbers():
    got = {c.name: len(set(c.scores)) for c in load_classes(decimals=0)}
    assert got == DISTINCT_WHOLE


def test_every_score_is_within_the_bounds(classes):
    for c in classes:
        assert c.U == 100 and c.L == 0
        assert all(c.L <= s <= c.U for s in c.scores)


def test_scores_have_the_resolution_asked_for():
    for c in load_classes(decimals=1):
        assert all(round(s * 10) == pytest.approx(s * 10, abs=1e-9) for s in c.scores)
    for c in load_classes(decimals=0):
        assert all(float(s).is_integer() for s in c.scores)


def test_whole_numbers_are_rounded_from_the_exact_sum_not_from_one_decimal():
    """Rounding once from the exact total, never twice.

    DDD-2013B has a student on 96.795: to one decimal that is 96.8, and
    rounding that again would give 97, but rounding the exact total straight to
    a whole number gives 97 as well - so the class is checked as a whole
    instead, where rounding twice does change the counts.
    """
    once = {c.name: sorted(c.scores) for c in load_classes(decimals=0)}
    twice = {c.name: sorted(float(round_half_up(Decimal(str(s)), 0))
                            for s in c.scores)
             for c in load_classes(decimals=1)}
    differing = [name for name in once if once[name] != twice[name]]
    assert differing, "the two routes agree everywhere; this test proves nothing"
    assert {c.name: len(set(c.scores)) for c in load_classes(decimals=0)} == DISTINCT_WHOLE


def test_load_class_by_name():
    c = load_class("BBB-2013J")
    assert c.name == "BBB-2013J" and c.module == "BBB" and c.presentation == "2013J"
    assert c.n == EXPECTED["BBB-2013J"][0]


def test_unknown_name_and_bad_resolution_are_refused():
    with pytest.raises(ValueError):
        load_class("ZZZ-2013J")
    with pytest.raises(ValueError):
        load_classes(decimals=3)


# --------------------------------------------------------------------------
# rounding, worked by hand (docs/analysis/15 section 8, step E2)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("total, decimals, expected", [
    ("6.25", 1, "6.3"),
    ("6.35", 1, "6.4"),
    ("62.5", 0, "63"),
])
def test_rounding_half_up_by_hand(total, decimals, expected):
    assert round_half_up(Decimal(total), decimals) == Decimal(expected)


def test_two_weights_of_the_same_score_give_exactly_16_6():
    """12.5 x 83 / 100 + 7.5 x 83 / 100 = 16.6 exactly, with no float error."""
    total = (Decimal("12.5") * Decimal(83) + Decimal("7.5") * Decimal(83)) / 100
    assert total == Decimal("16.6")
    assert round_half_up(total, 1) == Decimal("16.6")
