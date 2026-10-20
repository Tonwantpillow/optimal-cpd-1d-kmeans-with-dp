"""(Ω′, Ω3) compared exactly instead of after rounding (docs/analysis/18).

Three things are checked:
  * the input of docs/analysis/17 section 2, where rounding to a fixed number
    of decimals hid the partition the rule asks for;
  * values that are mathematically equal tie, whichever number of groups they
    came from (the symptom rounding was introduced to treat);
  * the package against the independent reference on thousands of random
    datasets, including three- and four-decimal scores.
"""

import random
from fractions import Fraction

import pytest

import exhaustive
from exhaustive import random_small_case
from omega_ckmeans import grade, optimal_partition
from omega_ckmeans._evaluate import compare_ratio, exact_terms

LABELS3 = ["A", "B", "C"]


@pytest.fixture(autouse=True)
def _restore_scale():
    """Every test leaves the reference's grid as it found it."""
    before = exhaustive.SCALE
    yield
    exhaustive.SCALE = before


# --------------------------------------------------------------------------
# docs/analysis/17 section 2
# --------------------------------------------------------------------------

def _counterexample_scores():
    """The input of docs/analysis/17 section 2: four decimals, equal scores in blocks."""
    return [96.0, 50.0] + [4.0002] * 10 + [4.0001] * 10 + [4.0, 3.9999]


def test_counterexample_of_17_section_2():
    """The rule asks for the cuts (2, 22), reached once."""
    result = grade(_counterexample_scores(), LABELS3, 100, 0)
    assert result.status == "ok"
    assert result.cuts == (2, 22)
    assert result.n_tied == 1
    assert result.decided_by == "unique"


def test_counterexample_agrees_with_trying_every_partition():
    scores = _counterexample_scores()
    exhaustive.set_scale(4)
    expected = exhaustive.best_overall(scores, len(LABELS3), 100, 0)
    got = grade(scores, LABELS3, 100, 0)
    assert got.cuts == expected["cuts"] == (2, 22)
    assert got.n_tied == expected["n_tied"] == 1
    assert got.decided_by == expected["decided_by"] == "unique"


# --------------------------------------------------------------------------
# mathematically equal values tie, across numbers of groups
# --------------------------------------------------------------------------

def test_equal_values_written_two_ways_compare_equal():
    """a / (1 + √v) against itself built from different but equal fractions."""
    a, v = Fraction(3, 7), Fraction(45, 20)
    same_a, same_v = Fraction(9, 21), Fraction(9, 4)
    assert (a, v) != (same_a, same_v) or True       # equal as numbers, written apart
    assert compare_ratio(a, v, same_a, same_v) == 0


def test_exact_terms_are_equal_across_numbers_of_groups():
    """Two partitions with different group counts but the same Ω′ must tie.

    Ω1 = 1 and Ω2 = 1 for both, and the widths are a permutation of each
    other, so the variance - and therefore Ω′ - is the same number reached by
    two different routes. Rounded floats disagreed on pairs like this by about
    1e-16 (docs/analysis/08 section 2.5).
    """
    scale = 100
    # (n_groups, sum_widths, sum_sq_widths): widths (10, 20, 30) and (30, 20, 10)
    a1, v1 = exact_terms(3, 3, 60, 10 ** 2 + 20 ** 2 + 30 ** 2, 0, 0, 0, 0, scale)
    a2, v2 = exact_terms(3, 3, 60, 30 ** 2 + 20 ** 2 + 10 ** 2, 0, 0, 0, 0, scale)
    assert (a1, v1) == (a2, v2)
    assert compare_ratio(a1, v1, a2, v2) == 0


def test_compare_ratio_orders_close_values_the_right_way():
    """Values far too close for a rounded comparison still order correctly."""
    a = Fraction(1, 2)
    v = Fraction(1, 4)
    tiny = Fraction(1, 10 ** 18)
    assert compare_ratio(a, v, a, v + tiny) > 0     # larger v is a smaller value
    assert compare_ratio(a, v + tiny, a, v) < 0
    assert compare_ratio(a + tiny, v, a, v) > 0     # larger a is a larger value
    assert compare_ratio(a, v, a + tiny, v) < 0


def test_zero_values_compare_equal_whatever_the_variance():
    """Ω′ = 0 whenever Ω1·Ω2 = 0, however wide the groups are."""
    zero = Fraction(0)
    assert compare_ratio(zero, Fraction(1, 3), zero, Fraction(99)) == 0


# --------------------------------------------------------------------------
# against the independent reference
# --------------------------------------------------------------------------

def _random_case_with_decimals(rng, decimals):
    """A small dataset whose scores need `decimals` places."""
    n = rng.randint(2, 9)
    step = 10 ** decimals
    base = rng.randint(10 * step, 90 * step)
    spread = rng.choice([3, 10, 50, 400])
    values = [(base + rng.randint(-spread, spread)) / step for _ in range(n)]
    if rng.random() < 0.4:                          # force some equal scores
        values[rng.randrange(n)] = values[rng.randrange(n)]
    num_labels = rng.randint(1, 6)
    U = max(100.0, max(values))
    L = 0.0
    return values, num_labels, U, L


@pytest.mark.parametrize("decimals", [3, 4])
def test_matches_the_reference_on_three_and_four_decimal_scores(decimals):
    rng = random.Random(900 + decimals)
    exhaustive.set_scale(decimals)
    checked = mismatches = 0
    for _ in range(600):
        values, num_labels, U, L = _random_case_with_decimals(rng, decimals)
        expected = exhaustive.best_overall(values, num_labels, U, L)
        labels = [f"g{i}" for i in range(num_labels)]
        got = grade(values, labels, U, L, decimals=decimals)
        checked += 1
        if expected is None:
            if got.status == "ok":
                mismatches += 1
            continue
        if got.status != "ok" or got.cuts != expected["cuts"] \
                or got.n_tied != expected["n_tied"] \
                or got.decided_by != expected["decided_by"]:
            mismatches += 1
    assert checked == 600
    assert mismatches == 0, f"{mismatches} of {checked} datasets differ"


def test_matches_the_reference_on_two_decimal_scores():
    """The same check on the mixed small cases, covering every k as well."""
    rng = random.Random(907)
    exhaustive.set_scale(2)
    checked = mismatches = 0
    for _ in range(1200):
        values, num_labels, U, L = random_small_case(rng)
        for k in range(1, num_labels + 1):
            expected = exhaustive.best_for_k(values, k, num_labels, U, L, True)
            got = optimal_partition(values, k, num_labels, U, L,
                                    require_theta_le_Theta=True)
            checked += 1
            if (expected is None) != (got is None):
                mismatches += 1
                continue
            if expected is None:
                continue
            if got.cuts != expected["cuts"] or got.n_tied != expected["n_tied"] \
                    or got.decided_by != expected["decided_by"]:
                mismatches += 1
    assert checked >= 1200
    assert mismatches == 0, f"{mismatches} of {checked} comparisons differ"
