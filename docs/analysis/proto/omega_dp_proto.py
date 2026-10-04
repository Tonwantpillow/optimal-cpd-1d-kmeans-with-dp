"""PROTOTYPE (sandbox only) — exact maximiser of Ω′ for a fixed number of groups N.

Idea, following Ckmeans.1d.dp: build the partition group by group over the sorted
distinct scores. withinss adds up per group; Ω′ does not, but for fixed N it is a
function of four quantities only:
    Sd   = sum of the gaps at the chosen cuts            (additive over cuts)
    Sp2  = sum of squared group widths                   (additive over groups)
    W    = widest group                                  (max over groups)
    c    = number of chosen cuts whose gap >= W          (additive once W's range is fixed)
So: split the possible values of W into ranges between consecutive gap values
(inside one range the set of "gaps >= W" never changes), and inside each range run
a DP whose state is (groups used, last score, Sd, c, "some group is wider than the
range's lower end") storing the smallest Sp2. For fixed (Sd, c) Ω1 and Ω2 are fixed
and Ω3 only improves as Sp2 shrinks, so keeping the minimum is exact.
Scores are put on an integer grid so every sum is exact.
Equal scores are never separated (the DP works on distinct scores).
"""
import math
from functools import reduce
import numpy as np

BIG = np.iinfo(np.int64).max // 4


def _omega(N, K, R, Sd, Sp2, Theta, Dmin, Dmax, scale, mode="plain"):
    theta = K - N
    if mode == "strict" and Theta != theta:
        return None
    if mode == "justified" and theta > Theta:
        return None
    if Theta < 1:
        o1 = (1.0 if theta == 0 else 0.0) if mode == "patched" else 1.0
    else:
        o1 = min(max(1 - abs(Theta - theta) / Theta, 0.0), 1.0)
    if N >= 3:
        den = Dmax - Dmin
        o2 = 1.0 if den == 0 else min(max((Sd - Dmin) / den, 0.0), 1.0)
    else:
        o2 = 1.0
    if N >= 2:
        var = (Sp2 - (R - Sd) ** 2 / N) / (N - 1)
        o3 = 1.0 / (1.0 + math.sqrt(max(var, 0.0)) / scale)
    else:
        o3 = 1.0
    return o1, o2, o3


def omega_dp(values, N, K, U, L, scale=100, mode="plain"):
    """Return dict(omega, o1, o2, o3, cuts) for the best Ω′ with exactly N groups, or None."""
    xs = np.sort(np.round(np.asarray(values, float) * scale).astype(np.int64))[::-1]
    u = np.unique(xs)[::-1]                       # distinct scores, descending
    n = len(u)
    if N < 1 or N > n:
        return None
    all_gaps = np.sort(xs[:-1] - xs[1:])          # includes zeros from equal scores
    Dmin = int(all_gaps[:N - 1].sum()); Dmax = int(all_gaps[::-1][:N - 1].sum())
    R = int(u[0] - u[-1])
    gu = int(round(U * scale)) - int(u[0]); gl = int(u[-1]) - int(round(L * scale))
    g = (u[:-1] - u[1:]).astype(np.int64)         # g[b-1]: gap at the cut after the first b distinct scores

    def cut_index(b):                             # distinct prefix length -> index in the full sorted list
        return int((xs >= u[b - 1]).sum())

    if N == 1:
        Theta = int(gu >= R) + int(gl >= R)
        o = _omega(1, K, R, 0, R * R, Theta, Dmin, Dmax, scale, mode)
        if o is None:
            return None
        return dict(omega=o[0] * o[1] * o[2], o1=o[0], o2=o[1], o3=o[2], cuts=(), intervals=1)

    q = int(reduce(math.gcd, g.tolist()))         # compress the Sd axis
    gq = g // q
    S = int(np.sort(gq)[::-1][:N - 1].sum())      # largest possible Sd (in units of q)
    W_lb = math.ceil((R - S * q) / N)             # the widest group cannot be narrower than this

    T = sorted(set(g.tolist()) | {gu, gl})
    lows = [-1] + T
    caps = T + [None]
    best = None; used = 0
    for low, cap in zip(lows, caps):
        if cap is not None and cap < W_lb:
            continue
        if low >= R:
            continue
        used += 1
        big = (g >= cap) if cap is not None else np.zeros(len(g), bool)
        bnd = (int(gu >= cap) + int(gl >= cap)) if cap is not None else 0
        C = min(N - 1, int(big.sum()))
        capv = cap if cap is not None else R
        layers = [None, np.full((n + 1, S + 1, C + 1, 2), BIG, np.int64)]
        for b in range(1, n + 1):
            w = int(u[0] - u[b - 1])
            if w > capv:
                break
            layers[1][b, 0, 0, int(w > low)] = w * w
        for m in range(2, N + 1):
            cur = np.full((n + 1, S + 1, C + 1, 2), BIG, np.int64)
            prev = layers[m - 1]
            for b in range(m, n + 1):
                tgt = cur[b]
                for a in range(b - 1, m - 2, -1):
                    w = int(u[a] - u[b - 1])
                    if w > capv:
                        break
                    ga = int(gq[a - 1]); ca = int(big[a - 1])
                    if ga > S or ca > C:
                        continue
                    src = prev[a][:S + 1 - ga, :C + 1 - ca, :]
                    if w > low:
                        cand = np.minimum(src[..., 0], src[..., 1]) + w * w
                        np.minimum(tgt[ga:, ca:, 1], cand, out=tgt[ga:, ca:, 1])
                    else:
                        cand = src + w * w
                        np.minimum(tgt[ga:, ca:, :], cand, out=tgt[ga:, ca:, :])
            layers.append(cur)
        fin = layers[N][n][:, :, 1]
        ss, cc = np.nonzero(fin < BIG)
        for s, c in zip(ss.tolist(), cc.tolist()):
            Sp2 = int(fin[s, c])
            o = _omega(N, K, R, s * q, Sp2, bnd + c, Dmin, Dmax, scale, mode)
            if o is None:
                continue
            key = (round(o[0] * o[1] * o[2], 12), round(o[1] * o[2], 12))
            if best is None or key > best["key"]:
                # backtrack
                cuts = []; m, b, s_, c_, f_, V = N, n, s, c, 1, Sp2
                while m > 1:
                    found = False
                    for a in range(b - 1, m - 2, -1):
                        w = int(u[a] - u[b - 1])
                        if w > capv:
                            break
                        ga = int(gq[a - 1]); ca = int(big[a - 1])
                        if s_ - ga < 0 or c_ - ca < 0:
                            continue
                        fprevs = (0, 1) if (w > low and f_ == 1) else ((f_,) if w <= low else ())
                        for fp in fprevs:
                            if layers[m - 1][a, s_ - ga, c_ - ca, fp] + w * w == V:
                                cuts.append(a); V -= w * w; s_ -= ga; c_ -= ca; f_ = fp; b = a; m -= 1
                                found = True; break
                        if found:
                            break
                    assert found, "backtrack failed"
                best = dict(key=key, omega=o[0] * o[1] * o[2], o1=o[0], o2=o[1], o3=o[2],
                            cuts=tuple(cut_index(a) for a in sorted(cuts)))
    if best is None:
        return None
    best["intervals"] = used
    return best


# ---------------------------------------------------------------------------
# Complete rule: outer layer + tie-breaking + grade letters
# ---------------------------------------------------------------------------
from fractions import Fraction


def _withinss(xs, cuts):
    """Exact within-group sum of squares (the Ckmeans objective), in grid units."""
    b = [0, *cuts, len(xs)]; tot = Fraction(0)
    for a, c in zip(b[:-1], b[1:]):
        g = [int(x) for x in xs[a:c]]; s = sum(g)
        tot += sum(x * x for x in g) - Fraction(s * s, len(g))
    return tot


def all_best_for_N(values, N, K, U, L, scale=100, mode="justified", cap=20000):
    """Every partition into N groups that ties on (Ω′, Ω3). Returns (key, [cuts...]) or None.
    Values are compared after rounding to 12 decimals (float noise between equal values is about 1e-16)."""
    xs = np.sort(np.round(np.asarray(values, float) * scale).astype(np.int64))[::-1]
    u = np.unique(xs)[::-1]; n = len(u)
    if N < 1 or N > n:
        return None
    all_gaps = np.sort(xs[:-1] - xs[1:])
    Dmin = int(all_gaps[:N - 1].sum()); Dmax = int(all_gaps[::-1][:N - 1].sum())
    R = int(u[0] - u[-1]); gu = int(round(U * scale)) - int(u[0]); gl = int(u[-1]) - int(round(L * scale))
    g = (u[:-1] - u[1:]).astype(np.int64)
    cut_index = lambda b: int((xs >= u[b - 1]).sum())
    k3 = lambda o: (round(o[0] * o[1] * o[2], 12), round(o[2], 12))
    if N == 1:
        o = _omega(1, K, R, 0, R * R, int(gu >= R) + int(gl >= R), Dmin, Dmax, scale, mode)
        return None if o is None else (k3(o), [()])
    q = int(reduce(math.gcd, g.tolist())); gq = g // q
    S = int(np.sort(gq)[::-1][:N - 1].sum()); W_lb = math.ceil((R - S * q) / N)
    T = sorted(set(g.tolist()) | {gu, gl}); best = None; found = []
    for low, cap_ in zip([-1] + T, T + [None]):
        if (cap_ is not None and cap_ < W_lb) or low >= R:
            continue
        big = (g >= cap_) if cap_ is not None else np.zeros(len(g), bool)
        bnd = (int(gu >= cap_) + int(gl >= cap_)) if cap_ is not None else 0
        C = min(N - 1, int(big.sum())); capv = cap_ if cap_ is not None else R
        layers = [None, np.full((n + 1, S + 1, C + 1, 2), BIG, np.int64)]
        for b in range(1, n + 1):
            w = int(u[0] - u[b - 1])
            if w > capv:
                break
            layers[1][b, 0, 0, int(w > low)] = w * w
        for m in range(2, N + 1):
            cur = np.full((n + 1, S + 1, C + 1, 2), BIG, np.int64); prev = layers[m - 1]
            for b in range(m, n + 1):
                tgt = cur[b]
                for a in range(b - 1, m - 2, -1):
                    w = int(u[a] - u[b - 1])
                    if w > capv:
                        break
                    ga = int(gq[a - 1]); ca = int(big[a - 1])
                    if ga > S or ca > C:
                        continue
                    src = prev[a][:S + 1 - ga, :C + 1 - ca, :]
                    if w > low:
                        np.minimum(tgt[ga:, ca:, 1], np.minimum(src[..., 0], src[..., 1]) + w * w, out=tgt[ga:, ca:, 1])
                    else:
                        np.minimum(tgt[ga:, ca:, :], src + w * w, out=tgt[ga:, ca:, :])
            layers.append(cur)

        def paths(m, b, s_, c_, f_, V):
            if m == 1:
                w = int(u[0] - u[b - 1])
                if s_ == 0 and c_ == 0 and w <= capv and int(w > low) == f_ and w * w == V:
                    yield []
                return
            for a in range(b - 1, m - 2, -1):
                w = int(u[a] - u[b - 1])
                if w > capv:
                    break
                ga = int(gq[a - 1]); ca = int(big[a - 1])
                if s_ - ga < 0 or c_ - ca < 0:
                    continue
                for fp in ((0, 1) if (w > low and f_ == 1) else ((f_,) if w <= low else ())):
                    if layers[m - 1][a, s_ - ga, c_ - ca, fp] + w * w == V:
                        for rest in paths(m - 1, a, s_ - ga, c_ - ca, fp, V - w * w):
                            yield rest + [a]

        fin = layers[N][n][:, :, 1]
        for s, c in zip(*[x.tolist() for x in np.nonzero(fin < BIG)]):
            o = _omega(N, K, R, s * q, int(fin[s, c]), bnd + c, Dmin, Dmax, scale, mode)
            if o is None:
                continue
            key = k3(o)
            if best is None or key > best:
                best = key; found = []
            if key == best:
                for p in paths(N, n, s, c, 1, int(fin[s, c])):
                    found.append(tuple(cut_index(a) for a in p))
                    if len(found) >= cap:
                        raise RuntimeError("too many tied partitions to list; never truncate silently")
    return None if best is None else (best, sorted(set(found)))


def grade(values, labels, U, L, scale=100):
    """Complete rule: allowed partitions are those with θ <= Θ; among them pick, in order,
    higher Ω′, higher Ω3 (more uniform grade widths), lower withinss, lower cut positions.
    Returns dict(N, cuts, omega, grades_used, n_tied, omega_is_zero) or None if nothing is allowed.
    n_tied counts the partitions with the same number of grades that tie on (Ω′, Ω3)."""
    K = len(labels)
    xs = np.sort(np.round(np.asarray(values, float) * scale).astype(np.int64))[::-1]
    best = None
    for N in range(1, min(K, len(np.unique(xs))) + 1):
        r = all_best_for_N(values, N, K, U, L, scale, "justified")
        if r is None:
            continue
        key3, cands = r
        for cuts in cands:                       # then: lower withinss, then the cut vector that is largest from the top grade down
            key = (key3, -_withinss(xs, cuts), cuts)
            if best is None or key > best[0]:
                best = (key, N, cuts, len(cands))
    if best is None:
        return None
    key, N, cuts, n_tied = best
    return dict(N=N, cuts=cuts, omega=key[0][0], n_tied=n_tied, omega_is_zero=key[0][0] == 0,
                grades_used=place_labels(xs / scale, cuts, labels, U, L))


def place_labels(v_desc, cuts, labels, U, L):
    """One skipped grade per qualifying gap; boundary gaps first (wider first), then internal gaps (wider first);
    equal widths: the lower position first."""
    v = np.asarray(v_desc, float); b = [0, *cuts, len(v)]
    hi = [v[a] for a in b[:-1]]; lo = [v[c - 1] for c in b[1:]]; N = len(hi)
    W = max(h - l for h, l in zip(hi, lo))
    gaps = [U - hi[0]] + [lo[i] - hi[i + 1] for i in range(N - 1)] + [lo[-1] - L]
    theta = len(labels) - N; qual = [p for p in range(N + 1) if gaps[p] >= W - 1e-12]
    if theta > len(qual):
        return None
    order = sorted(qual, key=lambda p: (0 if p in (0, N) else 1, -gaps[p], -p))   # equal width: lower position (fewer students moved down)
    skip = set(order[:theta]); out = []; k = 0
    for gi in range(N):
        if gi in skip:
            k += 1
        out.append(labels[k]); k += 1
    return out
