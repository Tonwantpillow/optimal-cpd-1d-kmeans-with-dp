"""Outer layer: how many grades to use, and which letter each group gets.

Outer rule: a grade may be left unused only when a gap supports it, θ <= Θ.
Among every allowed partition, for every number of groups N = 1..|L|, the one
with the highest Ω′ is chosen; ties go to the higher Ω3, then the lower
withinss, then the lower cut positions.

Too few distinct scores: an allowed partition
exists exactly when 2n′ + 1 >= |L|, n′ being the number of distinct scores.
Otherwise nothing is graded. The wording shown to the user belongs to the UI.

Letters: each unused grade sits at one qualifying
gap (a gap not narrower than the widest group). Boundary gaps are used first
(wider first), then gaps between groups (wider first); equal widths: the lower
position first.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Iterator, Optional

from ._evaluate import PartitionEvaluation, compare_ratio, evaluate_on_grid
from ._grid import build_grid, check_cuts
from ._search import Problem, best_for_k, count_partitions, iter_partitions


@dataclass(frozen=True)
class TiedGrading:
    """One grading with the best Ω′: a partition and where its unused grades sit."""
    cuts: tuple                     # positions in the scores sorted descending
    group_labels: tuple             # grade of each group, top group first
    skipped_labels: tuple
    evaluation: PartitionEvaluation
    chosen: bool                    # the grading `grade` returns


@dataclass(frozen=True)
class TiedGradings:
    """Every grading whose Ω′ equals the best.

    Two things multiply them: partitions that tie on Ω′ (whatever their Ω3),
    and, inside one partition, the choice of which qualifying gaps hold the
    unused grades, which changes the letters but never Ω′. The partitions are
    counted exactly; the gradings are produced one at a time, so a caller takes
    as many as it can show.
    """
    n_partitions: int               # partitions with the best Ω′
    gradings: Iterator[TiedGrading]  # the chosen grading first, then the others


@dataclass(frozen=True)
class GradeResult:
    """Result of `grade`.

    status is "ok" or "cannot_grade". The first block of fields is always set;
    the second only when status is "ok".
    """
    status: str
    n_distinct: int                 # n′
    num_labels: int                 # |L|
    max_labels_supported: int       # 2n′ + 1

    N: Optional[int] = None
    cuts: Optional[tuple] = None
    group_labels: Optional[tuple] = None    # grade of each group, top group first
    score_labels: Optional[tuple] = None    # grade of each score, in input order
    skipped_labels: Optional[tuple] = None  # grades left unused
    evaluation: Optional[PartitionEvaluation] = None
    n_tied: Optional[int] = None    # allowed partitions (any N) with the answer's Ω′ and Ω3
    tied: Optional[TiedGradings] = None     # only when asked for (list_ties)
    decided_by: Optional[str] = None        # "unique", "withinss" or "cut_position"
    warnings: tuple = ()            # "few_distinct_scores", "omega_zero"
    # One dict(N, allowed, omega_prime, cuts) for each N = 1..|L|: the best
    # allowed partition into N groups, both None when there is none.
    per_n: tuple = ()


def _check_labels(labels):
    labels = list(labels)
    if not labels:
        raise ValueError("labels must not be empty")
    if len(set(labels)) != len(labels):
        raise ValueError("labels must be distinct")
    return labels


def _qualifying_gaps(grid, cuts):
    """(number of groups, gap at each position, positions of the qualifying gaps).

    Position p is the gap above group p; position n_groups is the bottom gap.
    """
    xs = grid.xs
    bounds = [0, *cuts, grid.n]
    n_groups = len(bounds) - 1
    highs = [xs[a] for a in bounds[:-1]]
    lows = [xs[b - 1] for b in bounds[1:]]
    widest = max(h - l for h, l in zip(highs, lows))
    gaps = [grid.gamma_u, *(lows[i] - highs[i + 1] for i in range(n_groups - 1)), grid.gamma_l]
    return n_groups, gaps, [p for p in range(n_groups + 1) if gaps[p] >= widest]


def _labels_skipping(n_groups, skipped, labels):
    """Grade of each group when one unused grade sits at each position in `skipped`."""
    out, k = [], 0
    for group in range(n_groups):
        if group in skipped:
            k += 1
        out.append(labels[k])
        k += 1
    return out


def _default_skipped(n_groups, gaps, qualifying, theta):
    """The tie order's placement: boundary gaps first, wider first, lower first."""
    order = sorted(qualifying,
                   key=lambda p: (0 if p in (0, n_groups) else 1, -gaps[p], -p))
    return frozenset(order[:theta])


def _place_on_grid(grid, cuts, labels):
    """Grade of each group, or None when the partition leaves more grades unused
    than it has qualifying gaps (θ > Θ)."""
    n_groups, gaps, qualifying = _qualifying_gaps(grid, cuts)
    if n_groups > len(labels):
        raise ValueError(f"{n_groups} groups cannot be graded with {len(labels)} labels")
    theta = len(labels) - n_groups
    if theta > len(qualifying):
        return None
    return _labels_skipping(n_groups, _default_skipped(n_groups, gaps, qualifying, theta), labels)


def _placements(grid, cuts, labels):
    """Every grading of one partition: θ unused grades in θ distinct qualifying
    gaps, the tie order's choice first. All of them have the same Ω′."""
    n_groups, gaps, qualifying = _qualifying_gaps(grid, cuts)
    theta = len(labels) - n_groups
    default = _default_skipped(n_groups, gaps, qualifying, theta)
    choices = [frozenset(c) for c in combinations(qualifying, theta)]
    choices.sort(key=lambda c: c != default)        # stable: the rest keep their order
    return [_labels_skipping(n_groups, c, labels) for c in choices]


def place_labels(scores, cuts, labels, U, L, decimals=None):
    """Grade of each group of a given partition, top group first.

    Returns None when θ > Θ: the letters of such a partition cannot be derived
    from the partition alone.
    """
    labels = _check_labels(labels)
    grid = build_grid(scores, U, L, decimals)
    return _place_on_grid(grid, check_cuts(cuts, grid.n), labels)


def _tied_gradings(problem, allowed, best_key, chosen_cuts, labels):
    """Every grading with the best Ω′: the count of partitions, and the gradings lazily."""
    grid, num_labels = problem.grid, len(labels)
    best_ks = [k for k in sorted(allowed)
               if compare_ratio(allowed[k].key.a, allowed[k].key.v, best_key.a, best_key.v) == 0]
    n_partitions = sum(count_partitions(problem, k, allowed[k].omega_states) for k in best_ks)
    chosen_cuts = tuple(chosen_cuts)

    def gradings_of(cuts, chosen):
        evaluation = evaluate_on_grid(grid, cuts, num_labels)
        for index, group_labels in enumerate(_placements(grid, cuts, labels)):
            yield TiedGrading(
                cuts=cuts, group_labels=tuple(group_labels),
                skipped_labels=tuple(x for x in labels if x not in group_labels),
                evaluation=evaluation, chosen=chosen and index == 0)

    def every():
        yield from gradings_of(chosen_cuts, True)
        for k in best_ks:
            for cuts in iter_partitions(problem, k, allowed[k].omega_states):
                if tuple(cuts) != chosen_cuts:
                    yield from gradings_of(tuple(cuts), False)

    return TiedGradings(n_partitions=n_partitions, gradings=every())


def grade(scores, labels, U, L, decimals=None, list_ties=False):
    """Grade the scores with the complete rule.

    labels   : the grades available, best first; the number actually used is
               chosen by the rule
    U, L     : highest and lowest possible score
    decimals : resolution of the integer grid; None finds the smallest of 0..4
               that represents every score, U and L exactly
    list_ties : also give every grading with the same best Ω′
               (`GradeResult.tied`); not done when the best Ω′ is 0, where
               every allowed partition ties

    Returns a GradeResult.
    """
    labels = _check_labels(labels)
    num_labels = len(labels)
    grid = build_grid(scores, U, L, decimals)
    problem = Problem(grid)
    n_distinct = problem.n
    max_supported = 2 * n_distinct + 1
    if max_supported < num_labels:
        return GradeResult("cannot_grade", n_distinct, num_labels, max_supported)

    found = {n_groups: best_for_k(problem, n_groups, num_labels, True)
             for n_groups in range(1, min(num_labels, n_distinct) + 1)}
    allowed = {n_groups: r for n_groups, r in found.items() if r is not None}
    if not allowed:
        raise RuntimeError("no allowed partition although 2n' + 1 >= |L|; this is a defect")

    best_key = max(r.key for r in allowed.values())
    ties = None
    for r in allowed.values():
        if r.key == best_key:
            ties = r.ties.merge(ties)

    cuts = ties.cuts
    evaluation = evaluate_on_grid(grid, cuts, num_labels)
    group_labels = _place_on_grid(grid, cuts, labels)
    bounds = [0, *cuts, grid.n]
    score_labels = [None] * grid.n
    for label, a, b in zip(group_labels, bounds[:-1], bounds[1:]):
        for position in range(a, b):
            score_labels[grid.order[position]] = label

    warnings = []
    if n_distinct < num_labels:
        warnings.append("few_distinct_scores")
    # Exactly zero, not "rounds to zero": Ω′ = a / (1 + √v) is zero exactly
    # when a = Ω1·Ω2 is.
    if best_key.a == 0:
        warnings.append("omega_zero")

    tied = None
    if list_ties and best_key.a != 0:
        tied = _tied_gradings(problem, allowed, best_key, cuts, labels)

    per_n = tuple(
        dict(N=n_groups, allowed=n_groups in allowed,
             omega_prime=allowed[n_groups].key[0] if n_groups in allowed else None,
             cuts=allowed[n_groups].ties.cuts if n_groups in allowed else None)
        for n_groups in range(1, num_labels + 1))

    return GradeResult(
        "ok", n_distinct, num_labels, max_supported,
        N=len(cuts) + 1, cuts=cuts, group_labels=tuple(group_labels),
        score_labels=tuple(score_labels),
        skipped_labels=tuple(x for x in labels if x not in group_labels),
        evaluation=evaluation, n_tied=ties.n_tied, decided_by=ties.decided_by,
        warnings=tuple(warnings), per_n=per_n, tied=tied)
