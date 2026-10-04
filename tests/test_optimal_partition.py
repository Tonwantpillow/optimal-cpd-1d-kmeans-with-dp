"""Step 2 of docs/analysis/09: optimal_partition (inner layer and tie rule)."""

import random

import numpy as np
import pytest

import exhaustive
from exhaustive import random_small_case, separates_equal_scores
from omega_ckmeans import optimal_partition

# Best Ω′ on the real data for k = 1..8 (|L| = 8, U = 100, L = 0), from the prototype.
REAL_BEST = [1.0000000000, 0.1854897624, 0.0497979476, 0.0605452203,
             0.0643268007, 0.0658243149, 0.2706963173, 0.0708381164]


def test_matches_trying_every_partition():
    rng = random.Random(41)
    datasets = comparisons = mismatches = 0
    for _ in range(3000):
        v, num_labels, U, L = random_small_case(rng)
        datasets += 1
        for require in (False, True):
            for k in range(1, num_labels + 1):
                expected = exhaustive.best_for_k(v, k, num_labels, U, L, require)
                got = optimal_partition(v, k, num_labels, U, L, require_theta_le_Theta=require)
                comparisons += 1
                if expected is None or got is None:
                    mismatches += (expected is None) != (got is None)
                    continue
                assert not separates_equal_scores(v, got.cuts)
                if (got.cuts != expected["cuts"]
                        or abs(got.evaluation.omega_prime - expected["omega"]) > 1e-12
                        or got.n_tied != expected["n_tied"]
                        or got.decided_by != expected["decided_by"]):
                    mismatches += 1
    assert datasets >= 3000
    assert mismatches == 0, f"{mismatches} of {comparisons} comparisons differ"


def test_real_data_best_omega_for_each_k(real_scores):
    for k, expected in enumerate(REAL_BEST, start=1):
        r = optimal_partition(real_scores, k, 8, 100, 0)
        assert abs(r.evaluation.omega_prime - expected) <= 1e-9, (k, r.evaluation.omega_prime)
        assert not separates_equal_scores(real_scores, r.cuts)


def test_real_data_group_sizes_for_seven_groups(real_scores):
    r = optimal_partition(real_scores, 7, 8, 100, 0)
    sizes = np.diff([0, *r.cuts, len(real_scores)]).tolist()
    assert sizes == [6, 14, 30, 28, 35, 17, 9]


def test_real_data_with_the_outer_rule(real_scores):
    for k in range(1, 7):
        assert optimal_partition(real_scores, k, 8, 100, 0, require_theta_le_Theta=True) is None
    for k in (7, 8):
        r = optimal_partition(real_scores, k, 8, 100, 0, require_theta_le_Theta=True)
        assert abs(r.evaluation.omega_prime - REAL_BEST[k - 1]) <= 1e-9
        assert r.evaluation.theta_le_Theta
        assert not separates_equal_scores(real_scores, r.cuts)


def test_k_outside_the_labels_is_refused(real_scores):
    with pytest.raises(ValueError):
        optimal_partition(real_scores, 9, 8, 100, 0)
    with pytest.raises(ValueError):
        optimal_partition(real_scores, 0, 8, 100, 0)
