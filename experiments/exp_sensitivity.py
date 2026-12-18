"""Sensitivity to the shape parameters of h: eps of h_log and tau of h_sat (lambda = 0.5, k = 50).

Output: results/sensitivity_<model>.csv
"""
import sys

import pandas as pd

from common import LAMBDA, MODEL, REPEATS, cfg, eval_sample, out, setup

from src.algorithms import celf_rr, scale_free
from src.metrics import evaluate_rr

EPS = list(cfg.EXPERIMENT.eps_grid)
TAUS = list(cfg.EXPERIMENT.tau_grid)
K = cfg.EXPERIMENT.sensitivity_k
REPS = min(REPEATS, cfg.EXPERIMENT.sensitivity_repeats_max)


def main(datasets):
    rows = []
    for name in datasets:
        ev = None
        for rep in range(REPS):
            g, lab, rr = setup(name, seed=rep)
            ev = ev or eval_sample(g, lab)
            for h, key, values in [("log", "eps", EPS), ("sat", "tau", TAUS)]:
                for v in values:
                    obj = scale_free(rr, K, LAMBDA, h, [lab], **{key: v})
                    res = celf_rr(rr, obj, K)
                    rows.append(dict(model=MODEL, dataset=name, k=K, rep=rep, h=h, param=key, value=v,
                                     **evaluate_rr(ev, res["seeds"], lab)))
            print(f"[{MODEL}/{name}] rep={rep} done", flush=True)
        pd.DataFrame(rows).to_csv(out("sensitivity"), index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or ["email-eu-core", "ca-hepph", "epinions"])
