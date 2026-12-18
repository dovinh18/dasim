"""Spread-diversity trade-off: every method family swept over its own parameter.

families
  linear / sat / log : lambda in {0, 0.1, ..., 0.9}, scale-free normalisation (CC-DIM-linear, DA-sat, DA-log)
  log-raw            : DA-log with the raw normalisation sigma/n (shows why scale-free is needed)
  welfare            : Rahmattalabi et al. (2021) isoelastic welfare, alpha in {0.9, ..., -10}
  maximin            : Tsang et al. (2019) via SATURATE (single point)
One RR sample per dataset is shared by the whole sweep.
Output: results/tradeoff_<model>.csv
"""
import sys

import numpy as np
import pandas as pd

from common import MODEL, cfg, eval_sample, out, setup

from src.algorithms import celf_rr, maximin_saturate, scale_free, scale_refs
from src.metrics import evaluate_rr
from src.objective import Objective

LAMBDAS = np.array(cfg.EXPERIMENT.tradeoff_lambdas)
ALPHAS = list(cfg.EXPERIMENT.alpha_grid)
DATASETS = ["netscience", "email-eu-core", "ca-hepph", "epinions"]
KS = list(cfg.EXPERIMENT.tradeoff_k)


def main(datasets):
    rows = []
    for name in datasets:
        g, lab, rr = setup(name, seed=0)
        ev = eval_sample(g, lab)

        def record(k, family, param, seeds):
            rows.append(dict(model=MODEL, dataset=name, k=k, family=family, param=param,
                             **evaluate_rr(ev, seeds, lab)))

        for k in KS:
            for h in ["linear", "sat", "log"]:
                refs = scale_refs(rr, k, h, [lab])
                for lam in LAMBDAS:
                    record(k, h, lam, celf_rr(rr, scale_free(rr, k, lam, h, [lab], refs=refs), k)["seeds"])
            for lam in LAMBDAS:
                record(k, "log-raw", lam, celf_rr(rr, Objective(g.n, lam, "log", [lab]), k)["seeds"])
            for a in ALPHAS:
                obj = Objective(g.n, 1.0, "log", [lab], coef="size") if a == 0 else \
                    Objective(g.n, 1.0, "power", [lab], coef="size", alpha=a)
                record(k, "welfare", a, celf_rr(rr, obj, k)["seeds"])
            record(k, "maximin", np.nan, maximin_saturate(rr, lab, k)["seeds"])
            print(f"[{MODEL}/{name}] k={k} done", flush=True)
        pd.DataFrame(rows).to_csv(out("tradeoff"), index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or DATASETS)
