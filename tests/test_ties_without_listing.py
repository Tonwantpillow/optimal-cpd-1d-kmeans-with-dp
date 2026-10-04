"""Step 4 of docs/analysis/09: choosing among tied partitions without listing them."""

import os
import re
import time

import pytest

import omega_ckmeans
from omega_ckmeans import grade

EVEN_21 = list(range(0, 101, 5))
EVEN_28 = list(range(0, 82, 3))


def labels(n):
    return [f"G{i}" for i in range(1, n + 1)]


@pytest.mark.parametrize("num_labels, n_tied", [(12, 3960), (13, 12012)])
def test_number_of_tied_partitions(num_labels, n_tied):
    r = grade(EVEN_21, labels(num_labels), 100, 0)
    assert r.status == "ok"
    assert r.n_tied == n_tied


def test_case_that_was_too_large_to_list():
    start = time.perf_counter()
    r = grade(EVEN_28, labels(14), 100, 0)
    seconds = time.perf_counter() - start
    assert r.status == "ok"
    assert r.N == 13
    assert r.cuts == (3, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26)
    assert r.evaluation.omega_prime == pytest.approx(0.470233861679, abs=1e-12)
    assert r.n_tied == 78
    assert list(r.skipped_labels) == ["G1"]         # the top grade
    assert seconds <= 10


def test_no_ceiling_on_the_number_of_ties_is_left_in_the_package():
    folder = os.path.dirname(omega_ckmeans.__file__)
    pattern = re.compile(r"limit|ceiling|too.?many|truncat|20[_,]?000", re.IGNORECASE)
    hits = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                hits += [f"{name}:{i}" for i, line in enumerate(f, 1) if pattern.search(line)]
    assert hits == []
