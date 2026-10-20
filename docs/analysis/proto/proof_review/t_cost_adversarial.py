"""Looks for inputs where the tie pass (`_summarise_tied`, called once per running best key with a
fresh memo each time) costs a large share of the run. Uses the instrumentation of t_cost.py.

  python t_cost_adversarial.py
"""
import random

import t_cost
from t_cost import run

rng = random.Random(5)
rows = []
for name, n, gaps_of, nl in [
        ("gaps in {1,2}", 50, lambda: rng.choice([1, 2]), 12),
        ("gaps in {1,2}", 70, lambda: rng.choice([1, 2]), 14),
        ("gaps in {1,2,3}", 60, lambda: rng.choice([1, 2, 3]), 14),
        ("gaps in {2,3}", 45, lambda: rng.choice([2, 3]), 14),
        ("gaps in {1,5}", 60, lambda: rng.choice([1, 1, 1, 5]), 14),
        ("gaps 1 with a few 4", 90, lambda: rng.choice([1] * 9 + [4]), 14),
        ("gaps in {1..4}, dups", 60, lambda: rng.choice([1, 2, 3, 4]), 12)]:
    v = [0]
    for _ in range(n - 1):
        v.append(v[-1] + gaps_of())
    if "dups" in name:
        v += [rng.choice(v) for _ in range(40)]
    top = max(v)
    total, st = run(f"{name}, n'={n}", v, nl, top + rng.choice([0, 3]), 0)
    rows.append((name, n, st["summ_s"] / max(total, 1e-9)))
print("share of the run spent in the tie pass:", [(a, b, round(c, 3)) for a, b, c in rows])
