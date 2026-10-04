"""Comparison methods of docs/analysis/12 section 4 (omega_ckmeans.baselines)."""

import random
import time

import pytest

import exhaustive
from conftest import GRADES8, TABLE3, cuts_from_labels, load_paper_data, load_real_data
from omega_ckmeans import baselines, grade

# docs/analysis/12 table 2: the partition at the number of groups the paper prints.
# True: identical to the printed partition.
SAME_N_AS_PRINTED = {
    ("EMP1", "WGF-CPD"): (True, (1,)),
    ("EMP1", "K-CPD"): (True, (73,)),
    ("EMP1", "PAM-CPD"): (False, (73,)),
    ("EMP2", "WGF-CPD"): (False, (2, 28)),
    ("EMP2", "K-CPD"): (True, (11, 28)),
    ("EMP2", "PAM-CPD"): (True, (28, 47)),
    ("STD1", "WGF-CPD"): (True, (19, 41, 43, 44, 46, 47)),
    ("STD1", "K-CPD"): (True, (18, 26, 32, 41, 44, 47)),
    ("STD1", "PAM-CPD"): (False, (7, 19, 26, 32, 41, 44, 47)),
    ("STD2", "WGF-CPD"): (True, (4, 15, 30)),
    ("STD2", "K-CPD"): (False, (4, 15, 30)),
    ("STD2", "PAM-CPD"): (True, (15, 23, 30)),
}

# docs/analysis/12 table 3: for each method (N, Ω′, groups tried in each round),
# then what M-CPD takes, then the main method (N, Ω′).
LOOP_RESULTS = {
    "EMP1": ({"WGF-CPD": (2, 0.4130, [3, 2]), "K-CPD": (2, 0.8155, [3, 2]),
              "PAM-CPD": (2, 0.8155, [3, 2])}, ("K-CPD", 0.8155), (2, 0.9659)),
    "EMP2": ({"WGF-CPD": (3, 0.2743, [4, 3]), "K-CPD": (3, 0.3481, [4, 3]),
              "PAM-CPD": (3, 0.2171, [4, 3])}, ("K-CPD", 0.3481), (3, 0.4755)),
    "STD1": ({"WGF-CPD": (7, 0.7567, [8, 7]), "K-CPD": (6, 0.7908, [8, 7, 6]),
              "PAM-CPD": (7, 0.5639, [8, 7])}, ("K-CPD", 0.7908), (8, 0.8223)),
    "STD2": ({"WGF-CPD": (4, 0.1031, [5, 4]), "K-CPD": (4, 0.1031, [5, 4]),
              "PAM-CPD": (4, 0.1099, [5, 4])}, ("PAM-CPD", 0.1099), (4, 0.2121)),
    "real": ({"WGF-CPD": (7, 0.1168, [8, 7]), "K-CPD": (7, 0.1494, [8, 7]),
              "PAM-CPD": (7, 0.1140, [8, 7])}, ("K-CPD", 0.1494), (7, 0.2707)),
    "table3": ({"WGF-CPD": (3, 0.1537, [5, 4, 3]), "K-CPD": (3, 0.2381, [5, 4, 3]),
                "PAM-CPD": (3, 0.1696, [5, 4, 3])}, ("K-CPD", 0.2381), (3, 0.3623)),
}

TOLERANCE = 0.00005


def main_datasets():
    out = {name: (d["scores"], d["labels"], d["U"], d["L"])
           for name, d in load_paper_data().items()}
    out["real"] = (load_real_data()[0], GRADES8, 100, 0)
    out["table3"] = (TABLE3, ["A", "B", "C", "D", "F"], 100, 0)
    return out


def random_small_scores(rng):
    """2-11 scores: whole numbers, a narrow range, evenly spaced, or many repeats."""
    n = rng.randint(2, 11)
    kind = rng.choice(["int", "narrow", "even", "dups"])
    if kind == "int":
        return [rng.randint(10, 99) for _ in range(n)]
    if kind == "narrow":
        return [50 + rng.randint(0, 6) for _ in range(n)]
    if kind == "even":
        return [20 + 5 * i for i in range(n)]
    pool = [rng.randint(20, 95) for _ in range(rng.randint(2, 5))]
    return [rng.choice(pool) for _ in range(n)]


def test_partitions_match_trying_every_partition():
    rng = random.Random(5)
    datasets = cases = mismatches = 0
    for _ in range(700):
        v = random_small_scores(rng)
        datasets += 1
        xs = sorted(v, reverse=True)
        for k in range(1, 7):
            if k > len(set(v)):
                for method in baselines.METHODS:
                    assert baselines.partition_cuts(v, k, 100, 0, method) is None
                continue
            cases += 1
            expected = {
                "WGF-CPD": exhaustive.widest_gap_cuts(xs, k),
                "K-CPD": exhaustive.lowest_cost_cuts(xs, k, exhaustive.withinss),
                "PAM-CPD": exhaustive.lowest_cost_cuts(xs, k, exhaustive.absolute_deviation),
            }
            for method, cuts in expected.items():
                mismatches += baselines.partition_cuts(v, k, 100, 0, method) != cuts
    assert datasets >= 600
    assert cases >= 2000
    assert mismatches == 0


def test_same_number_of_groups_as_printed(paper_data):
    identical = 0
    for (name, method), (same, cuts) in SAME_N_AS_PRINTED.items():
        d = paper_data[name]
        printed = cuts_from_labels(d["printed"][method])
        own = baselines.partition_cuts(d["scores"], len(printed) + 1, d["U"], d["L"], method)
        assert own == cuts, (name, method)
        assert (own == printed) == same, (name, method)
        identical += own == printed
    assert identical == 8
    assert len(SAME_N_AS_PRINTED) == 12


def test_real_data_reproduces_both_rounds_done_by_hand():
    scores, round2 = load_real_data()
    round1 = load_real_data(column="grade_iter1")[1]
    chosen, tried = baselines.cpd_loop(scores, 8, 100, 0, "WGF-CPD")
    assert tried[0].cuts == cuts_from_labels(round1)
    assert tried[1].cuts == cuts_from_labels(round2)
    assert tried[0].cuts == (1, 19, 101, 113, 126, 134, 135)
    assert tried[1].cuts == (1, 19, 101, 113, 126, 134)


@pytest.mark.parametrize("name", list(LOOP_RESULTS))
def test_paper_loop_on_the_main_datasets(name):
    scores, labels, U, L = main_datasets()[name]
    methods, (taken, taken_omega), (our_n, our_omega) = LOOP_RESULTS[name]
    for method, (n_groups, omega, groups_tried) in methods.items():
        chosen, tried = baselines.cpd_loop(scores, len(labels), U, L, method)
        assert chosen.N == n_groups, method
        assert abs(chosen.omega_prime - omega) <= TOLERANCE, method
        assert [r.N for r in tried] == groups_tried, method
    winner, result, results = baselines.m_cpd(scores, len(labels), U, L)
    assert winner == taken
    assert abs(result.omega_prime - taken_omega) <= TOLERANCE
    assert set(results) == set(baselines.METHODS)
    ours = grade(scores, labels, U, L)
    assert ours.N == our_n
    assert abs(ours.evaluation.omega_prime - our_omega) <= TOLERANCE


def test_many_equally_wide_gaps_are_not_enumerated():
    start = time.perf_counter()
    cuts = baselines.partition_cuts(list(range(101)), 8, 100, 0, "WGF-CPD")
    seconds = time.perf_counter() - start
    assert cuts == (13, 26, 39, 52, 65, 77, 89)
    assert seconds <= 1


def test_unknown_method_is_refused():
    with pytest.raises(ValueError):
        baselines.partition_cuts([3, 2, 1], 2, 3, 1, "Z-score")
    with pytest.raises(ValueError):
        baselines.cpd_loop([3, 2, 1], 3, 3, 1, "Z-score")


def test_baselines_are_not_exported_from_the_package():
    import omega_ckmeans
    for name in ("baselines", "partition_cuts", "cpd_loop", "m_cpd"):
        assert name not in omega_ckmeans.__all__
