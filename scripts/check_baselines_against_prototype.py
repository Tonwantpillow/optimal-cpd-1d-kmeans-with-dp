"""The comparison methods of the package against the prototype they were built from.

Run from the repository root:

    python scripts/check_baselines_against_prototype.py

On each of the 810 class-like datasets of suite("int"), suite("int12") and
suite("dec1") of docs/analysis/proto/audit_tie_and_letters.py (U = 100, L = 0),
the cuts chosen by the paper's loop with each of the three methods, and the
method M-CPD takes, must be the same in `omega_ckmeans.baselines` and in
docs/analysis/proto/baselines_proto.py.

The exit status is 0 when nothing differs.
"""

import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "docs", "analysis", "proto"))
os.chdir(ROOT)

import baselines_proto as prototype                     # noqa: E402
from audit_tie_and_letters import suite                 # noqa: E402

from omega_ckmeans import baselines                     # noqa: E402


def main():
    total = different = 0
    start = time.perf_counter()
    for name in ("int", "int12", "dec1"):
        count = bad = 0
        for seed, n, kind, num_labels, scores in suite(name):
            old_winner, _, old = prototype.m_cpd(scores, num_labels, 100, 0)
            new_winner, _, new = baselines.m_cpd(scores, num_labels, 100, 0)
            count += 1
            same = old_winner == new_winner and all(
                tuple(old[method].cuts) == tuple(new[method].cuts)
                for method in baselines.METHODS)
            if not same:
                bad += 1
                print(f"  DIFFERENT: {name} seed={seed} n={n} {kind} labels={num_labels}")
        print(f"{name:<6} {count:>4} datasets, {bad} different "
              f"[{time.perf_counter() - start:.0f}s]", flush=True)
        total += count
        different += bad
    print(f"total: {total} datasets, {different} different")
    return total == 810 and different == 0


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
