"""grade: the outer layer, too few scores, and the grade letters."""

import random
from itertools import islice

import pytest

import exhaustive
from conftest import (GRADES8, TABLE3, cuts_from_labels, load_paper_data, load_real_data,
                      main_datasets)
from exhaustive import random_small_case
from omega_ckmeans import check_input, grade, place_labels

EVEN_21 = list(range(0, 101, 5))

# Ω′, then (grade, highest score, lowest score, people), then unused grades.
MAIN_RESULTS = {
    "EMP1": (0.9659, [("B", 3.00, 1.92, 70), ("C", 1.82, 0.79, 30)], ["A"]),
    "EMP2": (0.4755, [("1", 24, 21, 7), ("2", 20, 17, 21), ("3", 15, 11, 32)], ["4"]),
    "STD1": (0.8223, [("AA", 3.46, 3.04, 19), ("AB", 2.88, 2.74, 6), ("BB", 2.60, 2.00, 16),
                      ("BC", 1.78, 1.71, 2), ("CC", 1.55, 1.55, 1), ("CD", 1.33, 1.27, 2),
                      ("DD", 0.93, 0.93, 1), ("Fail", 0.37, 0.18, 3)], []),
    "STD2": (0.2121, [("A", 90, 75, 9), ("B", 70, 55, 9), ("C", 54, 39, 9), ("D", 38, 23, 13)],
             ["F"]),
    "real": (0.2707, [("A", 99.1, 91, 6), ("B+", 90.5, 82.33, 14), ("B", 81.07, 73, 30),
                      ("C+", 72.5, 64.5, 28), ("C", 63.89, 55.5, 35), ("D+", 53.5, 44.33, 17),
                      ("D", 43.5, 35, 9)], ["F"]),
    "table3": (0.3623, [("B", 82, 72, 5), ("C", 70, 61, 10), ("D", 59, 50, 15)], ["A", "F"]),
}


def test_complete_rule_matches_trying_every_partition():
    rng = random.Random(77)
    cases = mismatches = cannot = 0
    for _ in range(1000):
        v, num_labels, U, L = random_small_case(rng)
        expected = exhaustive.best_overall(v, num_labels, U, L)
        got = grade(v, list("ABCDEFGHI")[:num_labels], U, L)
        cases += 1
        # cannot_grade happens exactly when 2n' + 1 < |L|, in both the package and the reference
        too_few = 2 * len(set(v)) + 1 < num_labels
        assert (got.status == "cannot_grade") == too_few
        assert (expected is None) == too_few
        if too_few:
            cannot += 1
            assert (got.n_distinct, got.num_labels, got.max_labels_supported) == \
                (len(set(v)), num_labels, 2 * len(set(v)) + 1)
            continue
        if (got.status != "ok" or got.N != len(expected["cuts"]) + 1
                or got.cuts != expected["cuts"]
                or abs(got.evaluation.omega_prime - expected["omega"]) > 1e-12
                or got.n_tied != expected["n_tied"]
                or got.decided_by != expected["decided_by"]):
            mismatches += 1
    assert cases >= 900
    assert cannot > 0
    assert mismatches == 0


@pytest.mark.parametrize("name", list(MAIN_RESULTS))
def test_main_datasets(name):
    scores, labels, U, L = main_datasets()[name]
    omega, groups, skipped = MAIN_RESULTS[name]
    r = grade(scores, labels, U, L)
    assert r.status == "ok"
    assert abs(r.evaluation.omega_prime - omega) <= 0.00005
    xs = sorted(scores, reverse=True)
    bounds = [0, *r.cuts, len(xs)]
    got = [(label, xs[a], xs[b - 1], b - a)
           for label, a, b in zip(r.group_labels, bounds[:-1], bounds[1:])]
    assert got == [(label, pytest.approx(hi), pytest.approx(lo), people)
                   for label, hi, lo, people in groups]
    assert list(r.skipped_labels) == skipped
    assert r.n_tied == 1
    assert r.decided_by == "unique"


def test_letters_match_the_paper_and_the_manual_grading():
    """Where the letters land, against gradings done outside this package.

    Only the placement is checked, not the whole rule: each partition is given
    to place_labels and the letters it returns are compared with the grades the
    paper prints for its four datasets, with the two partitions of its Table 3,
    and with the 139 real scores graded by hand.
    """
    ok = total = 0
    for d in load_paper_data().values():
        for printed in d["printed"].values():
            cuts = cuts_from_labels(printed)
            got = place_labels(d["scores"], cuts, d["labels"], d["U"], d["L"])
            if got is None:                 # θ > Θ: letters cannot be derived
                continue
            total += 1
            ok += got == [printed[0]] + [printed[c] for c in cuts]
    for cuts, used in (((2, 4, 13), ["A", "B", "C", "D"]), ((4, 13), ["B", "C", "D"])):
        total += 1
        ok += place_labels(TABLE3, cuts, ["A", "B", "C", "D", "F"], 100, 0) == used
    scores, manual = load_real_data()
    cuts = cuts_from_labels(manual)
    total += 1
    ok += place_labels(scores, cuts, GRADES8, 100, 0) == [manual[0]] + [manual[c] for c in cuts]
    assert (ok, total) == (14, 14)


def test_too_few_distinct_scores():
    r = grade([88, 70, 55], GRADES8, 100, 0)
    assert r.status == "cannot_grade"
    assert (r.n_distinct, r.num_labels, r.max_labels_supported) == (3, 8, 7)


def test_few_distinct_scores_still_graded_with_a_warning():
    r = grade([55, 55, 70, 70, 70, 88], ["A", "B+", "B", "C+", "C", "D+", "D"], 100, 0)
    assert r.status == "ok"
    assert list(r.group_labels) == ["B+", "C+", "D+"]
    assert r.evaluation.omega_prime == pytest.approx(1.0, abs=1e-12)
    assert "few_distinct_scores" in r.warnings
    # in input order
    assert list(r.score_labels) == ["D+", "D+", "C+", "C+", "C+", "B+"]


def test_check_input_answers_as_grade_would():
    rng = random.Random(31)
    for _ in range(300):
        v, num_labels, U, L = random_small_case(rng)
        labels = list("ABCDEFGHI")[:num_labels]
        c = check_input(v, labels, U, L)
        r = grade(v, labels, U, L)
        assert c.gradable == (r.status == "ok")
        assert (c.n_distinct, c.num_labels, c.max_labels_supported) == \
            (r.n_distinct, r.num_labels, r.max_labels_supported)
        assert ("few_distinct_scores" in c.warnings) == (c.n_distinct < num_labels)
        assert ("few_labels" in c.warnings) == (num_labels < 3)
        if r.status == "ok":
            assert c.decimals == r.evaluation.decimals


@pytest.mark.parametrize("scores, labels", [
    ([105, 80, 60], ["A", "B", "C"]),           # above U
    ([1 / 3, 0.5, 0.25], ["A", "B", "C"]),      # off every grid
    ([90, 80], ["A", "A"]),                     # a grade twice
    ([90, 80], []),
])
def test_check_input_refuses_what_grade_refuses(scores, labels):
    with pytest.raises(ValueError):
        grade(scores, labels, 100, 0)
    with pytest.raises(ValueError):
        check_input(scores, labels, 100, 0)


def test_skipped_grades_sit_at_the_gaps_given():
    rng = random.Random(41)
    graded = 0
    for _ in range(300):
        v, num_labels, U, L = random_small_case(rng)
        labels = list("ABCDEFGHI")[:num_labels]
        r = grade(v, labels, U, L, list_ties=True)
        if r.status != "ok":
            continue
        graded += 1
        assert ("few_groups" in r.warnings) == (r.N < 3)
        tied = [] if r.tied is None else list(islice(r.tied.gradings, 50))
        for g in [r, *tied]:
            e = g.evaluation
            gaps = [e.gamma_u, *e.gaps, e.gamma_l]
            # One unused grade per gap, each at a gap not narrower than the widest group.
            assert len(set(g.skipped_gaps)) == len(g.skipped_gaps) == len(g.skipped_labels)
            assert all(gaps[p] >= max(e.widths) for p in g.skipped_gaps)
            # Gaps and groups from the top down give the grades in order.
            at = dict(zip(g.skipped_gaps, g.skipped_labels))
            walk = []
            for p in range(len(g.group_labels) + 1):
                walk += [at[p]] if p in at else []
                walk += [g.group_labels[p]] if p < len(g.group_labels) else []
            assert walk == labels
    assert graded > 200


def test_best_with_and_without_the_rule_for_every_number_of_grades():
    # One search gives both: per_n against trying every partition.
    rng = random.Random(53)
    checked = 0
    for _ in range(200):
        v, num_labels, U, L = random_small_case(rng)
        r = grade(v, list("ABCDEFGHI")[:num_labels], U, L, best_without_rule=True)
        if r.status != "ok":
            continue
        for row in r.per_n:
            if row["N"] > r.n_distinct:
                assert row["cuts"] is None and row["cuts_without_rule"] is None
                continue
            free = exhaustive.best_for_k(v, row["N"], num_labels, U, L)
            ruled = exhaustive.best_for_k(v, row["N"], num_labels, U, L, True)
            assert row["cuts_without_rule"] == free["cuts"]
            assert row["cuts"] == (None if ruled is None else ruled["cuts"])
            checked += 1
    assert checked > 500
    # Not asked for: not given.
    assert all(row["cuts_without_rule"] is None for row in grade(TABLE3, list("ABCDF"), 100, 0).per_n)


def test_best_omega_of_zero_is_returned_with_a_warning():
    r = grade([92, 25, 25], ["P", "F"], 96, 20)
    assert r.status == "ok"
    assert r.N == 2
    assert r.evaluation.omega_prime == 0
    assert "omega_zero" in r.warnings


def test_tie_decided_by_withinss():
    r = grade([64, 63, 62, 62, 60, 59, 59, 59], list("ABCDEFGH"), 100, 59)
    assert r.N == 4
    assert r.cuts == (2, 4, 5)
    assert r.evaluation.omega_prime == pytest.approx(0.666666666667, abs=1e-12)
    assert r.n_tied == 3
    assert r.decided_by == "withinss"
    assert list(r.group_labels) == ["B", "D", "F", "H"]


def test_tie_decided_by_cut_position():
    r = grade(EVEN_21, ["A", "B", "C", "D", "F"], 100, 0)
    assert r.N == 5
    assert r.cuts == (5, 9, 13, 17)
    assert r.evaluation.omega_prime == pytest.approx(0.309016994375, abs=1e-12)
    assert r.n_tied == 5
    assert r.decided_by == "cut_position"


@pytest.mark.parametrize("scores, cuts, labels, U, L, expected", [
    ([97, 62, 55, 47, 18], (1, 4), ["A", "B", "C", "D", "F"], 100, 0, ["A", "C", "D"]),
    ([95, 90, 60, 55, 12], (2, 4), ["A", "B", "C", "D"], 96, 0, ["A", "B", "C"]),
    ([90, 85, 80, 70, 65, 60], (3,), ["A", "B", "C"], 100, 50, ["A", "B"]),
])
def test_letter_placement(scores, cuts, labels, U, L, expected):
    assert place_labels(scores, cuts, labels, U, L) == expected


def test_table_per_number_of_grades(real_scores):
    r = grade(real_scores, GRADES8, 100, 0)
    assert [row["N"] for row in r.per_n] == list(range(1, 9))
    assert [row["allowed"] for row in r.per_n] == [False] * 6 + [True, True]
    assert r.per_n[6]["omega_prime"] == pytest.approx(0.2706963173, abs=1e-9)
    assert r.per_n[0]["omega_prime"] is None
    # Each allowed N carries its own best partition; the answer is one of them.
    assert r.per_n[6]["cuts"] == r.cuts
    assert r.per_n[7]["cuts"] == (1, 7, 14, 19, 126, 134, 135)
    assert r.per_n[0]["cuts"] is None


def test_duplicate_labels_are_refused():
    with pytest.raises(ValueError):
        grade([80, 70, 60], ["A", "B", "B"], 100, 0)
