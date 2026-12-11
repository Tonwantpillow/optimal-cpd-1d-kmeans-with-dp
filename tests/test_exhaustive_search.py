"""The search of exhaustive.py that keeps only the best partition, which the
experiments and the web server's check of DP-CPD use, gives the answer of
listing every partition."""

import random

import pytest

import exhaustive
from exhaustive import random_small_case


def test_best_allowed_gives_the_answer_of_best_overall():
    rng = random.Random(5)
    compared = 0
    for _ in range(400):
        v, num_labels, U, L = random_small_case(rng)
        expected = exhaustive.best_overall(v, num_labels, U, L)
        # Whole and half points: one decimal is exact, and leaves SCALE alone.
        got = exhaustive.best_allowed(v, num_labels, U, L, decimals=1)
        assert exhaustive.SCALE == 100
        assert (got is None) == (expected is None)
        if got is None:
            continue
        compared += 1
        assert got["cuts"] == tuple(expected["cuts"])
        assert got["N"] == len(got["cuts"]) + 1
        assert got["n_tied"] == expected["n_tied"]
        assert got["omega"] == pytest.approx(expected["omega"], abs=1e-12)
        xs, upper, lower = exhaustive.to_grid(v, U, L)
        assert (got["a"], got["v"]) == exhaustive.exact_omega(xs, got["cuts"], num_labels,
                                                               upper, lower)
        assert got["tried"] == exhaustive.count_partitions(len(set(v)), num_labels)
    assert compared > 300


def test_a_monitor_can_stop_the_search():
    calls = []

    def monitor(tried):
        calls.append(tried)
        return False

    scores = list(range(0, 60, 2))      # 30 distinct: 27,841 partitions at |L| = 5
    with pytest.raises(exhaustive.SearchCancelled):
        exhaustive.best_allowed(scores, 5, 100, 0, decimals=0, monitor=monitor)
    assert calls == [exhaustive.MONITOR_INTERVAL]
