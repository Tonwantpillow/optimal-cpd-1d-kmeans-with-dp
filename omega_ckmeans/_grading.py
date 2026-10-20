"""Outer layer: how many grades to use, and which letter each group gets.

Outer rule (docs/analysis/06): a grade may be left unused only when a gap
supports it, θ <= Θ. Among every allowed partition, for every number of groups
N = 1..|L|, the one with the highest Ω′ is chosen; ties are resolved by
docs/analysis/07 section 1.

Too few distinct scores (docs/analysis/07 section 2): an allowed partition
exists exactly when 2n′ + 1 >= |L|, n′ being the number of distinct scores.
Otherwise nothing is graded. The wording shown to the user belongs to the UI.

Letters (docs/analysis/07 section 3): each unused grade sits at one qualifying
gap (a gap not narrower than the widest group). Boundary gaps are used first
(wider first), then gaps between groups (wider first); equal widths: the lower
position first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ._evaluate import PartitionEvaluation, evaluate_on_grid
from ._grid import build_grid, check_cuts
from ._search import Problem, best_for_k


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
    decided_by: Optional[str] = None        # "unique", "withinss" or "cut_position"
    warnings: tuple = ()            # "few_distinct_scores", "omega_zero"
    per_n: tuple = ()               # one dict(N, allowed, omega_prime) for each N = 1..|L|


def _check_labels(labels):
    labels = list(labels)
    if not labels:
        raise ValueError("labels must not be empty")
    if len(set(labels)) != len(labels):
        raise ValueError("labels must be distinct")
    return labels


def _place_on_grid(grid, cuts, labels):
    """Grade of each group, or None when the partition leaves more grades unused
    than it has qualifying gaps (θ > Θ)."""
    xs = grid.xs
    bounds = [0, *cuts, grid.n]
    n_groups = len(bounds) - 1
    if n_groups > len(labels):
        raise ValueError(f"{n_groups} groups cannot be graded with {len(labels)} labels")
    highs = [xs[a] for a in bounds[:-1]]
    lows = [xs[b - 1] for b in bounds[1:]]
    widest = max(h - l for h, l in zip(highs, lows))
    # Position p is the gap above group p; position n_groups is the bottom gap.
    gaps = [grid.gamma_u, *(lows[i] - highs[i + 1] for i in range(n_groups - 1)), grid.gamma_l]
    qualifying = [p for p in range(n_groups + 1) if gaps[p] >= widest]
    theta = len(labels) - n_groups
    if theta > len(qualifying):
        return None
    order = sorted(qualifying,
                   key=lambda p: (0 if p in (0, n_groups) else 1, -gaps[p], -p))
    skipped = set(order[:theta])
    out, k = [], 0
    for group in range(n_groups):
        if group in skipped:
            k += 1
        out.append(labels[k])
        k += 1
    return out


def place_labels(scores, cuts, labels, U, L, decimals=None):
    """Grade of each group of a given partition, top group first.

    Returns None when θ > Θ: the letters of such a partition cannot be derived
    from the partition alone.
    """
    labels = _check_labels(labels)
    grid = build_grid(scores, U, L, decimals)
    return _place_on_grid(grid, check_cuts(cuts, grid.n), labels)


def grade(scores, labels, U, L, decimals=None):
    """Grade the scores with the complete rule.

    labels   : the grades available, best first; the number actually used is
               chosen by the rule
    U, L     : highest and lowest possible score
    decimals : resolution of the integer grid; None finds the smallest of 0..4
               that represents every score, U and L exactly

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

    per_n = tuple(
        dict(N=n_groups, allowed=n_groups in allowed,
             omega_prime=allowed[n_groups].key[0] if n_groups in allowed else None)
        for n_groups in range(1, num_labels + 1))

    return GradeResult(
        "ok", n_distinct, num_labels, max_supported,
        N=len(cuts) + 1, cuts=cuts, group_labels=tuple(group_labels),
        score_labels=tuple(score_labels),
        skipped_labels=tuple(x for x in labels if x not in group_labels),
        evaluation=evaluation, n_tied=ties.n_tied, decided_by=ties.decided_by,
        warnings=tuple(warnings), per_n=per_n)
