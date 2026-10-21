"""The generated datasets of table 7.

Three suites of classes drawn from five shapes of score distribution, with a
fixed seed per round so the same 810 datasets come out on every machine:

    int     whole-number scores, 20 to 300 students, 5 and 8 grades, 12 rounds
    int12   whole-number scores, 40 to 150 students, 12 grades, 6 rounds
    dec1    scores to one decimal place, 40 to 139 students, 5 and 8 grades,
            4 rounds

    for seed, n, kind, num_labels, scores in suite("int"):
        ...

Scores are clipped to 1..99, so the bounds U = 100 and L = 0 always lie outside
the data. Only numpy is used, and nothing here grades anything.
"""

from __future__ import annotations

import numpy as np


def gen(rng, kind, n, decimals):
    if kind == "normal":
        x = rng.normal(62, 13, n)
    elif kind == "skew":
        x = 95 - rng.gamma(2.2, 9, n)
    elif kind == "bimodal":
        x = np.concatenate([rng.normal(45, 7, n // 2), rng.normal(75, 7, n - n // 2)])
    elif kind == "outlier":
        x = np.concatenate([rng.normal(60, 9, n - 2), [97, 18]])
    else:
        x = rng.uniform(30, 95, n)
    return np.clip(np.round(x, decimals), 1, 99)


KINDS = ("normal", "skew", "bimodal", "outlier", "uniform")
SUITES = {"int": (0, [20, 40, 80, 150, 300], [5, 8], 12),
          "int12": (0, [40, 80, 150], [12], 6),
          "dec1": (1, [40, 80, 139], [5, 8], 4)}


def suite(name):
    """(seed, students, shape, grades, scores) of every dataset of one suite.

    One generator per round feeds every size and shape of that round in turn,
    so the scores depend on the order below; it must not be changed.
    """
    dec, sizes, Ks, seeds = SUITES[name]
    for seed in range(seeds):
        rng = np.random.default_rng(1000 + seed)
        for n in sizes:
            for kind in KINDS:
                v = gen(rng, kind, n, dec)
                for K in Ks:
                    yield seed, n, kind, K, v
