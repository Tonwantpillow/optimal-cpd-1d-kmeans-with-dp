"""Every grading with the best Ω′, checked against trying every partition.

A grading is a partition plus where its unused grades sit. Partitions that tie
on Ω′ (whatever their Ω3) and placements of the unused grades in different
qualifying gaps all give the same Ω′, so all of them are listed.
"""

import random
from math import comb

import pytest

from omega_ckmeans import grade

import exhaustive as ex


def brute_force_ties(scores, num_labels, U, L):
    """{cuts: number of placements} of every allowed partition with the best Ω′."""
    xs, upper, lower = ex.to_grid(scores, U, L)
    allowed_cuts = [c for c in range(1, len(xs)) if xs[c - 1] != xs[c]]
    n_distinct = len(set(xs))
    found = []
    for n_groups in range(1, min(num_labels, n_distinct) + 1):
        for cuts in ex.combinations(allowed_cuts, n_groups - 1):
            _, _, _, theta, Theta = ex.omega(xs, cuts, num_labels, upper, lower)
            if theta > Theta:
                continue
            a, v = ex.exact_omega(xs, cuts, num_labels, upper, lower)
            found.append((a, v, cuts, comb(Theta, theta)))
    best = found[0]
    for item in found:
        if ex.cmp_exact(item[0], item[1], best[0], best[1]) > 0:
            best = item
    if best[0] == 0:
        return None
    return {cuts: placements for a, v, cuts, placements in found
            if ex.cmp_exact(a, v, best[0], best[1]) == 0}


def labels(n):
    return [f"G{i}" for i in range(1, n + 1)]


def test_matches_brute_force_on_random_small_cases():
    rng = random.Random(20261210)
    checked = 0
    for _ in range(600):
        scores, num_labels, U, L = ex.random_small_case(rng)
        ex.set_scale(1 if any(x != int(x) for x in scores) else 0)
        r = grade(scores, labels(num_labels), U, L, list_ties=True)
        if r.status != "ok":
            continue
        expected = brute_force_ties(scores, num_labels, U, L)
        if expected is None:
            assert r.tied is None
            continue
        gradings = list(r.tied.gradings)

        assert r.tied.n_partitions == len(expected)
        assert {g.cuts for g in gradings} == set(expected)
        assert len(gradings) == sum(expected.values())
        # No grading twice, and each one's letters are a real placement.
        assert len({(g.cuts, g.group_labels) for g in gradings}) == len(gradings)
        for g in gradings:
            assert g.evaluation.theta_le_Theta
            assert len(g.skipped_labels) == num_labels - g.evaluation.N
        # The grading `grade` returns comes first, and only it is marked.
        assert gradings[0].chosen
        assert gradings[0].cuts == r.cuts
        assert gradings[0].group_labels == r.group_labels
        assert sum(g.chosen for g in gradings) == 1
        checked += 1
    ex.set_scale(2)
    assert checked > 300


def test_skipped_grade_can_sit_in_any_qualifying_gap():
    # Two groups of width 1; the gaps above (9), between (39) and below (50)
    # all qualify, so the one unused grade can sit in any of the three.
    r = grade([90, 91, 50, 51], ["A", "B", "C"], 100, 0, list_ties=True)
    gradings = list(r.tied.gradings)
    assert r.tied.n_partitions == 1
    assert [g.group_labels for g in gradings] == [("A", "B"), ("B", "C"), ("A", "C")]
    assert [g.skipped_labels for g in gradings] == [("C",), ("A",), ("B",)]
    assert len({g.evaluation.omega_prime for g in gradings}) == 1


def test_not_listed_without_asking():
    assert grade([90, 80, 70], ["A", "B", "C"], 100, 0).tied is None


@pytest.mark.parametrize("num_labels", [12, 13])
def test_counts_agree_with_the_tie_count_on_large_ties(num_labels):
    # Evenly spaced scores: thousands of partitions tie on (Ω′, Ω3), and the
    # count of partitions tied on Ω′ alone can only be larger.
    r = grade(list(range(0, 101, 5)), labels(num_labels), 100, 0, list_ties=True)
    assert r.tied.n_partitions >= r.n_tied
    first = next(r.tied.gradings)
    assert first.chosen and first.cuts == r.cuts
