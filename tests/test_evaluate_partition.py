"""evaluate_partition: Ω′ of a given partition."""

import random

import numpy as np
import pytest

from conftest import TABLE3, cuts_from_labels
from omega_ckmeans import evaluate_partition
from optimal_cpd_omega_prime import calculate_omega_prime

# Values this package computes for Tables 4-7 of the paper.
# STD1 K-CPD is 0.3424, not the 0.68 printed in the paper: the paper's table
# contradicts itself in that cell.
PAPER_TABLES = {
    "EMP1": {"WGF-CPD": 0.4130, "K-CPD": 0.8155, "PAM-CPD": 0.4036, "Z-score": 0.0},
    "EMP2": {"WGF-CPD": 0.2171, "K-CPD": 0.3481, "PAM-CPD": 0.2171, "Z-score": 0.0},
    "STD1": {"WGF-CPD": 0.7567, "K-CPD": 0.3424, "PAM-CPD": 0.5996, "Z-score": 0.0},
    "STD2": {"WGF-CPD": 0.1031, "K-CPD": 0.0826, "PAM-CPD": 0.1099, "Z-score": 0.0},
}

EQUAL_GAPS = [92.03, 85.82, 63.51, 44.59, 43.77, 27.08]      # Δ(max) = Δ(min) when N = 6
EXACT_GAP = [1.0, 0.7, 0.4]                                   # the gap equals the widest grade


@pytest.mark.parametrize("cuts, theta, Theta, sigma, omega", [
    ((2, 4, 13), 1, 2, 5.0662, 0.0824),      # A1
    ((4, 13), 2, 2, 2.8868, 0.2205),         # A2
])
def test_table3_of_the_paper(cuts, theta, Theta, sigma, omega):
    r = evaluate_partition(TABLE3, cuts, 5, 100, 0)
    assert r.theta == theta
    assert r.Theta == Theta
    assert abs(r.sigma - sigma) <= 0.0001
    assert abs(r.omega_prime - omega) <= 0.0001


def test_tables_4_to_7_of_the_paper(paper_data):
    checked = 0
    for name, expected in PAPER_TABLES.items():
        d = paper_data[name]
        for method, value in expected.items():
            cuts = cuts_from_labels(d["printed"][method])
            r = evaluate_partition(d["scores"], cuts, len(d["labels"]), d["U"], d["L"])
            assert abs(r.omega_prime - value) <= 0.0001, (name, method, r.omega_prime)
            checked += 1
    assert checked == 16


def test_omega2_is_one_when_widest_and_narrowest_gap_sums_are_equal():
    r = evaluate_partition(EQUAL_GAPS, (1, 2, 3, 4, 5), 7, 110, 10)
    assert r.omega2 == 1
    assert abs(r.omega_prime - 0.142857) <= 1e-6


def test_gap_equal_to_the_widest_grade_counts_in_Theta():
    r = evaluate_partition(EXACT_GAP, (2,), 3, 1.0, 0.4)
    assert r.Theta == 1


def test_d_min_and_d_max_are_the_narrowest_and_widest_gaps():
    r = evaluate_partition([90, 85, 85, 70, 40, 39], (1, 3, 5), 5, 100, 0)
    # Gaps between neighbours 5, 0, 15, 30, 1: the three narrowest add up to
    # 0 + 1 + 5, the three widest to 30 + 15 + 5.
    assert (r.d_min, r.d_max) == (6.0, 50.0)


def test_agrees_with_the_float_calculator_on_whole_number_scores():
    rng = random.Random(2026)
    cases, worst = 0, 0.0
    while cases < 2500:
        n = rng.randint(2, 40)
        scores = sorted((rng.randint(0, 100) for _ in range(n)), reverse=True)
        num_labels = rng.randint(1, 9)
        n_groups = rng.randint(1, min(num_labels, n))
        cuts = tuple(sorted(rng.sample(range(1, n), n_groups - 1)))
        U = rng.choice([100, max(scores), max(scores) + rng.randint(0, 20)])
        L = rng.choice([0, min(scores), max(0, min(scores) - rng.randint(0, 20))])
        new = evaluate_partition(scores, cuts, num_labels, U, L)
        old = calculate_omega_prime(np.array(scores, float), cuts, num_labels, U, L,
                                    return_details=True)
        assert (new.N, new.theta, new.Theta) == (old.N, old.theta, old.Theta)
        worst = max(worst, abs(new.omega_prime - old.omega_prime),
                    abs(new.omega1 - old.omega1), abs(new.omega2 - old.omega2),
                    abs(new.omega3 - old.omega3))
        cases += 1
    assert cases >= 2000
    assert worst <= 1e-9


def test_known_defects_of_the_float_calculator_are_still_there():
    """Records the two defects of calculate_omega_prime, the earlier code.

    When this test fails, someone has fixed the old function: update this test
    and the notes that describe the defects.
    """
    v = np.array(EQUAL_GAPS)
    old = calculate_omega_prime(v, (1, 2, 3, 4, 5), 7, 110, 10, return_details=True)
    assert old.omega2 == 0

    old = calculate_omega_prime(np.array(EXACT_GAP), (2,), 3, 1.0, 0.4, return_details=True)
    assert old.Theta == 0


def test_grid_resolution_is_detected():
    r = evaluate_partition([12.125, 10.5, 3.0], (1,), 3, 20, 0)
    assert r.decimals == 3


def test_scores_off_every_grid_are_refused():
    with pytest.raises(ValueError):
        evaluate_partition([1 / 3, 0.5, 0.25], (1,), 3, 1, 0)


def test_upper_bound_below_the_highest_score_is_refused():
    with pytest.raises(ValueError):
        evaluate_partition([95, 80, 60], (1,), 3, 90, 0)
