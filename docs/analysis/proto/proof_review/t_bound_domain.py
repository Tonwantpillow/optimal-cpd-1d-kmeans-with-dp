"""Largest score range (in score units) for which section 8.2 guarantees "no rounded tie inside a class"
for every N = 2..14, with the bound as written and with the tighter bound of t_rounding.py."""
from t_rounding import doc_bound, tight_bound

for d in (2, 3, 4):
    for name, f in (("as written", doc_bound), ("tighter", tight_bound)):
        lo, hi = 0.01, 1e5
        for _ in range(200):
            mid = (lo + hi) / 2
            if all(f(d, mid, N) > 1e-12 for N in range(2, 15)):
                lo = mid
            else:
                hi = mid
        print(f"d={d} bound {name:10}: guaranteed for every N in 2..14 when the score range is below {lo:.1f}")
