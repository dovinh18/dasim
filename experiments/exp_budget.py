"""Matched spread budget: every tunable family gets the same allowance beta of spread loss and uses
its most diversity-oriented parameter within that allowance.

  DA-log, DA-sat, CC-DIM-linear : largest lambda (grid 0.05) with spread >= (1 - beta) * greedy IM
  Welfare (Rahmattalabi'21)     : most egalitarian alpha (grid 0.9 ... -10) under the same rule
  Maximin, Comm-Quota           : no knob, recorded once with whatever spread they lose
Seeds are optimised on R_tr, the spread used by the rule is measured on the independent check sample R_val,
and every seed set is evaluated on the evaluation sample R_te.
Output: results/budget_<model>.csv
"""
import sys

import numpy as np
import pandas as pd

from common import DATASETS, MODEL, REPEATS, cfg, eval_sample, part, setup

from src.algorithms import celf_rr, comm_quota, lambda_path, maximin_saturate, pick_budget, scale_refs
from src.metrics import evaluate_rr
from src.objective import Objective

BETAS = list(cfg.LAMBDA.beta_choices)
ALPHAS = list(cfg.EXPERIMENT.alpha_grid)
KS = list(cfg.EXPERIMENT.tradeoff_k)
FAMILIES = [("DA-log (ours)", "log"), ("DA-sat (ours)", "sat"), ("CC-DIM-linear", "linear")]


def welfare_obj(n, lab, a):
    return Objective(n, 1.0, "log", [lab], coef="size") if a == 0 else \
        Objective(n, 1.0, "power", [lab], coef="size", alpha=a)


def main(datasets):
    for name in datasets:
        rows = []
        ev = None
        for rep in range(REPEATS):
            g, lab, rr = setup(name, seed=rep)
            ev = ev or eval_sample(g, lab)

            def record(k, family, beta, param, seeds):
                rows.append(dict(model=MODEL, dataset=name, k=k, rep=rep, family=family, beta=beta, param=param,
                                 spread_opt=rr.estimate(seeds)[0], **evaluate_rr(ev, seeds, lab)))

            for k in KS:
                im = celf_rr(rr, Objective(g.n, 0.0), k)
                s_im = rr.check.estimate(im["seeds"])[0]
                record(k, "CELF-IM", np.nan, np.nan, im["seeds"])
                for fam, h in FAMILIES:
                    refs = scale_refs(rr, k, h, [lab])
                    path = lambda_path(rr, k, h, [lab], refs=refs, measure=rr.check)
                    for beta in BETAS:
                        lam, res, _ = pick_budget(path, beta)
                        record(k, fam, beta, lam, res["seeds"])
                wpath = [(1.0, im, s_im)]
                for a in ALPHAS:
                    res = celf_rr(rr, welfare_obj(g.n, lab, a), k)
                    wpath.append((a, res, rr.check.estimate(res["seeds"])[0]))
                for beta in BETAS:
                    a, res, _ = pick_budget(wpath, beta)
                    record(k, "Welfare (Rahm.'21)", beta, a, res["seeds"])
                record(k, "Maximin (Tsang'19)", np.nan, np.nan, maximin_saturate(rr, lab, k)["seeds"])
                record(k, "Comm-Quota", np.nan, np.nan, comm_quota(rr, lab, k)["seeds"])
            print(f"[{MODEL}/{name}] rep={rep} done", flush=True)
        pd.DataFrame(rows).to_csv(part("budget", name), index=False)


if __name__ == "__main__":
    main(sys.argv[1:] or DATASETS)
