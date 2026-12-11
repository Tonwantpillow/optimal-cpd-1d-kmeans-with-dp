"""Scores on an integer grid.

Every gap, width, Θ and withinss in this package is computed on integers so
that "a gap equal to the widest grade" is decided exactly. A score x is stored
as round(x * 10**decimals); the conversion is refused when it is not exact.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np

MAX_DECIMALS = 4
# A value counts as "on the grid" when it is within this many grid units of an
# integer. Anything further off is a real mismatch, not float noise.
GRID_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Grid:
    """The scores sorted descending, with U and L, all in grid units."""
    decimals: int
    scale: int
    xs: tuple            # scores, descending
    order: tuple         # order[i] = position in the input of xs[i]
    upper: int           # U
    lower: int           # L

    @property
    def n(self):
        return len(self.xs)

    @property
    def gamma_u(self):
        return self.upper - self.xs[0]

    @property
    def gamma_l(self):
        return self.xs[-1] - self.lower

    @property
    def span(self):
        return self.xs[0] - self.xs[-1]

    def distinct(self):
        """Distinct scores, descending."""
        return sorted(set(self.xs), reverse=True)

    @cached_property
    def adjacent_gaps_sorted(self):
        """Gaps between neighbouring scores (zeros for equal scores), ascending.
        Sorted once per grid: every evaluation of a partition reads them."""
        return tuple(sorted(a - b for a, b in zip(self.xs[:-1], self.xs[1:])))


def _on_grid(values, scale):
    """Integer grid positions of `values`, or None when any is off the grid."""
    scaled = np.asarray(values, dtype=float) * scale
    nearest = np.rint(scaled)
    if np.any(np.abs(scaled - nearest) > GRID_TOLERANCE):
        return None
    return [int(v) for v in nearest]


def build_grid(scores, U, L, decimals=None):
    """Validate the input and put it on the integer grid.

    decimals=None picks the smallest number of decimals in 0..MAX_DECIMALS that
    represents every score, U and L exactly. A given `decimals` is checked the
    same way. Nothing is ever rounded silently: ValueError is raised instead.
    """
    try:
        arr = np.asarray(scores, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("scores must be real numbers") from exc
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("scores must be a non-empty one-dimensional sequence")
    if not np.all(np.isfinite(arr)):
        raise ValueError("scores must be finite real numbers")
    try:
        U, L = float(U), float(L)
    except (TypeError, ValueError) as exc:
        raise ValueError("U and L must be real numbers") from exc
    if not (np.isfinite(U) and np.isfinite(L)):
        raise ValueError("U and L must be finite real numbers")
    if arr.max() > U:
        raise ValueError(f"a score ({arr.max():g}) is above U ({U:g})")
    if arr.min() < L:
        raise ValueError(f"a score ({arr.min():g}) is below L ({L:g})")

    if decimals is None:
        candidates = range(MAX_DECIMALS + 1)
    else:
        if isinstance(decimals, bool) or int(decimals) != decimals \
                or not 0 <= decimals <= MAX_DECIMALS:
            raise ValueError(f"decimals must be an integer in 0..{MAX_DECIMALS}")
        candidates = [int(decimals)]

    for d in candidates:
        scale = 10 ** d
        grid_scores = _on_grid(arr, scale)
        bounds = _on_grid([U, L], scale)
        if grid_scores is None or bounds is None:
            continue
        # Stable sort: equal scores keep their input order.
        order = sorted(range(len(grid_scores)), key=lambda i: -grid_scores[i])
        return Grid(decimals=d, scale=scale,
                    xs=tuple(grid_scores[i] for i in order), order=tuple(order),
                    upper=bounds[0], lower=bounds[1])

    if decimals is None:
        raise ValueError(
            f"scores, U and L cannot be represented exactly with 0..{MAX_DECIMALS} "
            "decimals; round the scores to a fixed resolution first")
    raise ValueError(
        f"scores, U and L cannot be represented exactly with {decimals} decimals")


def check_num_labels(num_labels):
    if isinstance(num_labels, bool) or int(num_labels) != num_labels or num_labels < 1:
        raise ValueError("num_labels must be a positive integer")
    return int(num_labels)


def check_cuts(cuts, n):
    """Cuts as a sorted tuple of start-of-new-group indices in 1..n-1."""
    out = tuple(sorted(int(c) for c in cuts))
    if any(int(c) != c for c in cuts):
        raise ValueError("cuts must be integers")
    if len(set(out)) != len(out):
        raise ValueError("cuts must be distinct")
    if out and (out[0] < 1 or out[-1] > n - 1):
        raise ValueError(f"cuts must lie in 1..{n - 1}")
    return out
