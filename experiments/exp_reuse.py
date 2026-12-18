"""Sample reuse: the whole lambda sweep from ONE stratified RR sample.

'naive' : a fresh RR sample of size theta for every lambda (usual practice);
'reuse' : one sample, shared by all lambdas.
Only sampling + seed selection is timed (evaluation excluded on both sides).
theta grows toward the size required by the (1 - 1/e - eps) analysis
(IMM bound, eps ~ 0.1, is ~4e5 RR sets on Epinions for k = 50).
Output: results/reuse_timing.csv
"""
import sys
import time

import numpy as np
import pandas as pd

from common import MIN_FRAC, RESULTS, cfg

from src import graphs
from src.algorithms import celf_rr, scale_free, scale_refs
from src.ris import RRCollection

LAMBDAS = np.round(np.linspace(0, 1, cfg.EXPERIMENT.reuse_lambdas_n), 2)
THETAS = list(cfg.EXPERIMENT.reuse_thetas)
K = cfg.EXPERIMENT.reuse_k


def main(datasets):
    rows = []
    for name in datasets:
        g = graphs.load(name)
        lab = graphs.communities(g, min_frac=MIN_FRAC.get(name, 0.0))
        RRCollection(g, 1000, strata=lab, seed=0)          # warm-up (numba JIT)
        for theta in THETAS:
            t0 = time.perf_counter()
            rr = RRCollection(g, theta, strata=lab, seed=0)
            gen = time.perf_counter() - t0
            t0 = time.perf_counter()
            refs = scale_refs(rr, K, "log", [lab])                 # once for the whole sweep
            for lam in LAMBDAS:
                celf_rr(rr, scale_free(rr, K, lam, "log", [lab], refs=refs), K)
            sel = time.perf_counter() - t0
            t_reuse = gen + sel
            del rr
            t0 = time.perf_counter()
            for i, lam in enumerate(LAMBDAS):
                rr_i = RRCollection(g, theta, strata=lab, seed=100 + i)
                celf_rr(rr_i, scale_free(rr_i, K, lam, "log", [lab]), K)
                del rr_i
            t_naive = time.perf_counter() - t0
            rows.append(dict(dataset=name, theta=theta, k=K, n_lambda=len(LAMBDAS), gen_time=gen,
                             select_time=sel, t_reuse=t_reuse, t_naive=t_naive, speedup=t_naive / t_reuse))
            print(f"[{name}] theta={theta:>9,d} gen={gen:6.2f}s select(11)={sel:6.2f}s "
                  f"reuse={t_reuse:6.2f}s naive={t_naive:7.2f}s x{t_naive / t_reuse:.1f}", flush=True)
        pd.DataFrame(rows).to_csv(f"{RESULTS}/reuse_timing.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or ["email-eu-core", "ca-hepph", "epinions"])
