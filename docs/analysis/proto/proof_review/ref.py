"""Independent exact reference for the review of docs/analysis/13.

Nothing here imports the package under review. Everything is computed from the
definitions in section 2 of the proof, group by group, with exact rational
arithmetic. The only irrational quantity is sigma = sqrt(var); comparisons of
Omega' = A / (1 + sqrt(var)) are decided exactly by squaring (cmp_omega).
"""
from fractions import Fraction as F
from itertools import combinations


def sgn(x):
    return (x > 0) - (x < 0)


class Inst:
    """Scores on the integer grid (any order), U, L, scale = 10**d."""

    def __init__(self, xs, U, L, scale=1):
        self.xs = sorted((int(x) for x in xs), reverse=True)
        self.U, self.L, self.scale = int(U), int(L), int(scale)
        assert self.U >= self.xs[0] and self.L <= self.xs[-1]
        self.u = sorted(set(self.xs), reverse=True)
        self.nd = len(self.u)
        self.g = [a - b for a, b in zip(self.u[:-1], self.u[1:])]
        self.gu = self.U - self.u[0]
        self.gl = self.u[-1] - self.L
        self.R = self.u[0] - self.u[-1]
        self.adj = sorted(a - b for a, b in zip(self.xs[:-1], self.xs[1:]))
        self.starts = [self.xs.index(v) for v in self.u] + [len(self.xs)]
        self.t = sorted(set(self.g) | {self.gu, self.gl})     # thresholds of Lemma 2

    def prefixes(self, N):
        """Every partition of the distinct scores into N contiguous groups."""
        return combinations(range(1, self.nd), N - 1)


def omega1(Theta, theta):
    if Theta == 0:
        return F(1)
    return max(F(0), 1 - F(abs(Theta - theta), Theta))


def describe(inst, prefix):
    """Everything about one partition that does not depend on |L|, from the definition."""
    xs = inst.xs
    bounds = [0, *(inst.starts[b] for b in prefix), len(xs)]
    groups = [xs[a:b] for a, b in zip(bounds[:-1], bounds[1:])]
    N = len(groups)
    widths = [g[0] - g[-1] for g in groups]
    gaps = [groups[i][-1] - groups[i + 1][0] for i in range(N - 1)]
    W = max(widths)
    Theta = sum(x >= W for x in [inst.gu, *gaps, inst.gl])
    Sd, Sp2 = sum(gaps), sum(w * w for w in widths)
    if N >= 3:
        dmin, dmax = sum(inst.adj[:N - 1]), sum(inst.adj[-(N - 1):])
        o2 = F(1) if dmax == dmin else F(Sd - dmin, dmax - dmin)
        assert 0 <= o2 <= 1
    else:
        o2 = F(1)
    if N >= 2:
        mean = F(sum(widths), N)
        var = sum((w - mean) ** 2 for w in widths) / (N - 1) / inst.scale ** 2
    else:
        var = F(0)
    wss = F(0)
    for g in groups:
        wss += sum(x * x for x in g) - F(sum(g) ** 2, len(g))
    return dict(prefix=tuple(prefix), cuts=tuple(bounds[1:-1]), N=N, widths=widths, gaps=gaps,
                W=W, Theta=Theta, Sd=Sd, Sp2=Sp2, o2=o2, var=var, wss=wss)


def cmp_omega(A1, v1, A2, v2):
    """Exact sign of A1/(1+sqrt(v1)) - A2/(1+sqrt(v2)); A >= 0, v >= 0 rationals."""
    X = A1 - A2
    sX = sgn(X)
    sY = sgn(A1 * A1 * v2 - A2 * A2 * v1)          # sign of Y = A1*sqrt(v2) - A2*sqrt(v1)
    if sX == 0:
        return sY
    if sY == 0 or sX == sY:
        return sX
    # opposite signs: compare X^2 with Y^2 = A1^2 v2 + A2^2 v1 - T, T = 2 A1 A2 sqrt(v1 v2) >= 0
    Z = X * X - A1 * A1 * v2 - A2 * A2 * v1        # X^2 - Y^2 = Z + T
    T2 = 4 * A1 * A1 * A2 * A2 * v1 * v2
    if Z >= 0:
        s = 1 if (Z > 0 or T2 > 0) else 0
    else:
        s = sgn(T2 - Z * Z)
    return sX if s > 0 else (sY if s < 0 else 0)


def cmp_kappa(a, b):
    """Exact lexicographic comparison of kappa = (Omega', Omega3); a, b = (A, var)."""
    c = cmp_omega(a[0], a[1], b[0], b[1])
    if c:
        return c
    return sgn(b[1] - a[1])                         # smaller var = larger Omega3


def best_exact(records):
    """records: list of (A, var, wss, cuts). Returns (winner, n_tied, n_lowest) under the
    order (1) Omega' (2) Omega3 (3) withinss (4) lower cuts, all exact."""
    if not records:
        return None
    top = records[0]
    for r in records[1:]:
        if cmp_kappa((r[0], r[1]), (top[0], top[1])) > 0:
            top = r
    tied = [r for r in records if cmp_kappa((r[0], r[1]), (top[0], top[1])) == 0]
    low = min(r[2] for r in tied)
    lowest = [r for r in tied if r[2] == low]
    # rule (4): at the first cut that differs, the cut at the lower score (larger index) wins
    win = lowest[0]
    for r in lowest[1:]:
        a, b = r[3], win[3]
        first = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), None)
        assert first is not None, ("no first differing cut", a, b)
        if a[first] > b[first]:
            win = r
    return win, len(tied), len(lowest)


def records_for(inst, N, num_labels, restricted):
    out = []
    theta = num_labels - N
    for prefix in inst.prefixes(N):
        d = describe(inst, prefix)
        if restricted and theta > d["Theta"]:
            continue
        A = omega1(d["Theta"], theta) * d["o2"]
        out.append((A, d["var"], d["wss"], d["cuts"]))
    return out
