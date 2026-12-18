"""Greedy vs CELF, Monte Carlo vs RIS: running time, #evaluations and quality.

Output: results/runtime.csv
"""
import sys
import time

import pandas as pd

from common import RESULTS, eval_sample, setup

from src.algorithms import celf_mc, celf_rr, greedy_mc, greedy_rr
from src.metrics import evaluate_rr
from src.objective import Objective

CONF = {"netscience": 20, "email-eu-core": 10}   # dataset -> k (Greedy-MC is O(k n R))
R_MC = 200


def main(datasets):
    rows = []
    for name in datasets:
        k = CONF[name]
        g, lab, rr = setup(name, seed=0)
        ev = eval_sample(g, lab)
        for lam, h in [(0.0, "linear"), (0.5, "log")]:
            obj = Objective(g.n, lam, h, [lab])
            runs = {                                     # single thread everywhere for a fair comparison
                "Greedy-MC": lambda: greedy_mc(g, obj, k, R=R_MC, n_threads=1),
                "CELF-MC": lambda: celf_mc(g, obj, k, R=R_MC, n_threads=1),
                "Greedy-RIS": lambda: greedy_rr(rr, obj, k),
                "CELF-RIS": lambda: celf_rr(rr, obj, k),
            }
            for mname, fn in runs.items():
                t0 = time.perf_counter()
                res = fn()
                t = time.perf_counter() - t0 + (rr.gen_time if "RIS" in mname else 0.0)
                sigma, (s,) = ev.estimate(res["seeds"], [lab])
                m = evaluate_rr(ev, res["seeds"], lab)
                rows.append(dict(dataset=name, k=k, objective="IM" if lam == 0 else "DA-log",
                                 method=mname, time=t, evals=res["evals"],
                                 F=obj.value(sigma, s), **m))
                print(f"[{name}] {rows[-1]['objective']:6s} {mname:10s} t={t:8.2f}s evals={res['evals']:7d} "
                      f"F={rows[-1]['F']:.4f} spread={m['spread']:.1f}", flush=True)
        pd.DataFrame(rows).to_csv(f"{RESULTS}/runtime.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or list(CONF))
