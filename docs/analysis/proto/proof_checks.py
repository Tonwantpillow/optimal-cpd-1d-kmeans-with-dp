"""Numbers and checks behind docs/analysis/13 (proof of optimality and cost of the search).
Run from the repository root:  python -X utf8 docs/analysis/proto/proof_checks.py <part>
  sizes    for each main dataset and each number of groups k: how many ranges of the widest width are
           processed, the size of the Sd axis (S) and of the c axis (C), and the number of table cells
  lemmas   on random partitions: (1) Ω′ recomputed from (Sd, Sp2, Θ) alone equals the evaluator's Ω′;
           (2) the partition lies in exactly one range and Θ = (qualifying boundary gaps) + c there;
           (3) with (range, Sd, c) fixed, a larger Sp2 never gives a larger key
"""
import _paths, math, random, sys
from functools import reduce

from omega_ckmeans._evaluate import COMPARE_DECIMALS, evaluate_on_grid, gap_extremes, omega_terms
from omega_ckmeans._grid import build_grid
from omega_ckmeans._search import Problem
from pilot_experiment_design import datasets


def ranges_for(problem, k):
    """The ranges best_for_k processes for k >= 2: (low, high, big, boundary), plus S and q."""
    grid = problem.grid; g = problem.g; span, gu, gl = grid.span, grid.gamma_u, grid.gamma_l
    q = reduce(math.gcd, g); gq = [x // q for x in g]
    n_sd = sum(sorted(gq, reverse=True)[:k - 1]); bound = math.ceil((span - n_sd * q) / k)
    thresholds = sorted(set(g) | {gu, gl}); out = []
    for low, high in zip([-1] + thresholds, thresholds + [None]):
        if (high is not None and high < bound) or low >= span:
            continue
        if high is None:
            out.append((low, None, [0] * len(g), 0))
        else:
            out.append((low, high, [int(x >= high) for x in g], int(gu >= high) + int(gl >= high)))
    return out, len(thresholds) + 1, n_sd, q


def part_sizes():
    print("data      n'  k   ranges processed / all   S (Sd axis)   C (c axis, largest)   table cells, all ranges and layers")
    for name, d in datasets().items():
        p = Problem(build_grid(d["scores"], d["U"], d["L"]))
        for k in range(2, min(len(d["labels"]), p.n) + 1):
            rs, total, n_sd, q = ranges_for(p, k)
            c_max = max(min(k - 1, sum(big)) for _, _, big, _ in rs) + 1
            cells = sum((k - 1 + 1) * (p.n + 1) * (n_sd + 1) * (min(k - 1, sum(big)) + 1) * 2 for _, _, big, _ in rs)
            print(f"{name:8} {p.n:3} {k:2}   {len(rs):4} / {total:<4}            {n_sd + 1:8,}       {c_max:3}                 {cells:15,}")


def part_lemmas():
    rng = random.Random(3); checked = bad1 = bad2 = 0; groups = {}
    for name, d in datasets().items():
        grid = build_grid(d["scores"], d["U"], d["L"]); p = Problem(grid); nl = len(d["labels"])
        for _ in range(4000):
            k = rng.randint(2, min(nl, p.n)); prefix = tuple(sorted(rng.sample(range(1, p.n), k - 1)))
            cuts = tuple(p.starts[b] for b in prefix); e = evaluate_on_grid(grid, cuts, nl)
            bounds = [0, *prefix, p.n]
            widths = [p.u[a] - p.u[b - 1] for a, b in zip(bounds[:-1], bounds[1:])]
            sd = sum(p.g[b - 1] for b in prefix); sp2 = sum(w * w for w in widths); W = max(widths)
            assert sum(widths) + sd == grid.span
            rs, _, _, _ = ranges_for(p, k)
            inside = [(low, high, big, boundary) for low, high, big, boundary in rs if low < W and (high is None or W <= high)]
            checked += 1
            if len(inside) != 1:
                bad2 += 1; continue
            low, high, big, boundary = inside[0]; c = sum(big[b - 1] for b in prefix)
            if boundary + c != e.Theta:
                bad2 += 1
            d_min, d_max = gap_extremes(p.gaps_sorted, k)
            o1, o2, o3, _ = omega_terms(k, nl, grid.span - sd, sp2, sd, boundary + c, d_min, d_max, grid.scale)
            if abs(o1 * o2 * o3 - e.omega_prime) > 1e-12:
                bad1 += 1
            key = (round(o1 * o2 * o3, COMPARE_DECIMALS), round(o3, COMPARE_DECIMALS))
            groups.setdefault((name, k, low, sd, c), []).append((sp2, key))
    bad3 = pairs = 0
    for items in groups.values():
        items.sort()
        for (s1, k1), (s2, k2) in zip(items[:-1], items[1:]):
            if s1 < s2:
                pairs += 1; bad3 += k2 > k1
    print(f"random partitions checked: {checked}")
    print(f"  (1) Ω′ from (Sd, Sp2, Θ) differs from the evaluator: {bad1}")
    print(f"  (2) not in exactly one range, or Θ != boundary + c: {bad2}")
    print(f"  (3) pairs with the same (range, Sd, c) and different Sp2: {pairs}; larger Sp2 with a larger key: {bad3}")


if __name__ == "__main__":
    {"sizes": part_sizes, "lemmas": part_lemmas}[sys.argv[1]]()
