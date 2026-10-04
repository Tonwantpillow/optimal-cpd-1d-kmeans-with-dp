"""Recompute Ω′ for every method/dataset printed in Tables 4-7 of the CPD paper."""
import _paths, csv, json, os, numpy as np
from optimal_cpd_omega_prime import calculate_omega_prime
P = os.path.join(_paths.PROTO, "paper_data"); meta = json.load(open(os.path.join(P, "meta.json")))
for name, m in meta.items():
    rows = list(csv.DictReader(open(os.path.join(P, name + ".csv"), encoding="utf-8")))
    v = np.array([float(r["score"]) for r in rows]); K = len(m["labels"])
    print(f"{name}: n={len(v)} |L|={K} U={m['U']} L={m['L']}")
    for meth, rep in m["reported"].items():
        lab = [r[meth] for r in rows]; cuts = tuple(i for i in range(1, len(lab)) if lab[i] != lab[i - 1])
        r = calculate_omega_prime(v, cuts, K, m["U"], m["L"], return_details=True)
        dec = len(str(rep).split(".")[1]); ok = abs(round(r.omega_prime, dec) - rep) < 0.51 * 10 ** -dec
        print(f"  {meth:<8} N={r.N} θ={r.theta} Θ={r.Theta}  Ω′={r.omega_prime:.4f}  paper={rep}  {'MATCH' if ok else 'DIFF'}")
