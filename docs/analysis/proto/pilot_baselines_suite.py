"""Re-written comparison methods and our rule on the 810 class-like datasets of audit_tie_and_letters.suite.
Run from the repository root:  python docs/analysis/proto/pilot_baselines_suite.py [int|int12|dec1 ...]
Prints, per suite: which method M-CPD takes, how often its result passes θ <= Θ, and our Ω′ against M-CPD's.
The last line of each suite is a fingerprint of the baseline results (for comparing another implementation).

On Windows run with  python -X utf8 ...  : the output contains characters outside the console code page.
"""
import _paths, hashlib, sys, time

import omega_ckmeans as K
import baselines_proto as B
from audit_tie_and_letters import suite
from pilot_experiment_design import GRADES8


def labels_for(num_labels):
    if num_labels == 8:
        return GRADES8
    if num_labels == 5:
        return ["A", "B", "C", "D", "F"]
    return [f"G{i}" for i in range(1, num_labels + 1)]


if __name__ == "__main__":
    for name in sys.argv[1:] or ("int", "int12", "dec1"):
        t = time.time(); h = hashlib.sha256(); count = 0
        wins = {m: 0 for m in B.PARTITIONERS}; passes = 0; higher = equal = lower = no_grade = 0
        lower_pass = 0; ratios = []
        for seed, n, kind, num_labels, scores in suite(name):
            labels = labels_for(num_labels); count += 1
            winner, best, res = B.m_cpd(scores, num_labels, 100, 0)
            for m, e in res.items():
                h.update(f"{name}|{seed}|{n}|{kind}|{num_labels}|{m}|{e.cuts}\n".encode())
            wins[winner] += 1; passes += best.theta_le_Theta
            ours = K.grade(scores, labels, 100, 0)
            if ours.status != "ok":
                no_grade += 1; continue
            a, b = round(ours.evaluation.omega_prime, 12), round(best.omega_prime, 12)
            higher += a > b; equal += a == b; lower += a < b
            lower_pass += (a < b) and best.theta_le_Theta
            if a > 0:
                ratios.append(b / a)
        ratios.sort()
        med = ratios[len(ratios) // 2] if ratios else float("nan")
        print(f"{name}: {count} datasets [{time.time() - t:.0f}s]")
        print(f"  M-CPD takes: {wins}; its result passes θ <= Θ in {passes}")
        print(f"  our Ω′ higher {higher}, equal {equal}, lower {lower} (of these M-CPD passes θ <= Θ: {lower_pass}); "
              f"we do not grade: {no_grade}")
        print(f"  M-CPD Ω′ as a share of ours: median {med:.3f}, lowest {ratios[0]:.3f}, highest {ratios[-1]:.3f}")
        print(f"  fingerprint of the three methods' cuts: {h.hexdigest()[:16]}", flush=True)
