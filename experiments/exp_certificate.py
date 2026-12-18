"""Data-dependent approximation certificates (src/certify.py) at the sample size actually used.

For CELF-IM and for CC-DIM-linear / DA-log with the spread budget BETA:
  sample_ratio_online : F_R_tr(S_g) / online bound of Leskovec et al. (2007) on the optimisation sample R_tr
  sample_ratio        : same with the LP-dual bound (deterministic, sample problem)
  cert_ratio          : F(S_g) >= cert_ratio * OPT for the TRUE objective, probability >= 1 - delta (= 0.95),
                        using the independent evaluation sample R_te
Output: results/certificate_<model>.csv (merged from results/parts by merge_parts.py).
"""
import os
import sys
import time

import pandas as pd

from common import BETA, DATASETS, MODEL, cfg, eval_sample, part, setup

from src.algorithms import budget_lambda, celf_rr
from src.certify import certificate
from src.objective import Objective

KS = list(cfg.EXPERIMENT.tradeoff_k)
REPS = int(os.environ.get("CERT_REPS", cfg.EXPERIMENT.certificate_repeats))
ITERS2 = int(os.environ.get("CERT_ITERS", cfg.CERT.iters2))   # subgradient steps on R_te; fewer = looser but still valid bound
DELTA = cfg.CERT.delta


def main(datasets):
    for name in datasets:
        rows, ev = [], None
        for rep in range(REPS):
            g, lab, rr = setup(name, seed=rep)
            ev = ev or eval_sample(g, lab)
            for k in KS:
                for meth, h in [("CELF-IM", None), ("CC-DIM-linear", "linear"), ("DA-log (ours)", "log")]:
                    if h is None:
                        obj, lam = Objective(g.n, 0.0, "log", [lab]), 0.0
                        seeds = celf_rr(rr, Objective(g.n, 0.0), k)["seeds"]
                    else:
                        r = budget_lambda(rr, k, h, [lab], BETA, check=rr.check)
                        obj, lam, seeds = r["obj"], r["lam"], r["seeds"]
                    t0 = time.perf_counter()
                    c = certificate(rr, ev, obj, seeds, k, lab, delta=DELTA, iters2=ITERS2)
                    rows.append(dict(model=MODEL, dataset=name, k=k, rep=rep, method=meth, lam=lam, delta=DELTA,
                                     theta_opt=rr.size, theta_eval=ev.size, iters2=ITERS2, time_cert=time.perf_counter() - t0, **c))
                    print(f"[{MODEL}/{name}] rep={rep} k={k} {meth}: sample {c['sample_ratio']:.3f} "
                          f"(online {c['sample_ratio_online']:.3f}), certified {c['cert_ratio']:.3f}", flush=True)
        pd.DataFrame(rows).to_csv(part("certificate", name), index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or DATASETS)
