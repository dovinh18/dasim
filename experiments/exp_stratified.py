"""Accuracy of per-community estimates: Stratified RIS vs plain (uniform-root) RIS at the same sample size.

For a fixed seed set S (the stored CELF-IM seeds, k = 50, repeat 0) the ground truth sigma_j(S) is
taken from a large Monte Carlo run. Each repeat draws one stratified sample (theta_opt, floor
min_per_stratum per community) and one uniform sample with exactly as many RR sets, and records
sigma_hat_j(S) of both. Output: results/stratified_error.csv (one row per dataset, community, repeat).
Run: python experiments/exp_stratified.py [dataset ...]   (IC-WC, the experiments' default setting)
"""
import sys

import numpy as np
import pandas as pd

from common import MIN_FRAC, MODEL, RESULTS, cfg, theta_opt

from src import graphs
from src.ris import RRCollection
from src.sampling import mc_activation

DATASETS = ["netscience", "email-eu-core", "ca-hepph"]
REPS = 20
MC_RUNS = 20_000
K = 50


def stored_seeds(name: str) -> list[int]:
    d = pd.read_csv(f"{RESULTS}/main_{MODEL}.csv")
    row = d[(d.dataset == name) & (d.method == "CELF-IM") & (d.k == K) & (d.rep == 0)].iloc[0]
    return [int(s) for s in str(row.seeds).split()]


def main(datasets):
    rows = []
    for name in datasets:
        g = graphs.load(name, MODEL, cfg.DIFFUSION.p_ic)
        lab = graphs.communities(g, min_frac=MIN_FRAC.get(name, 0.0))
        sizes = np.bincount(lab)
        seeds = stored_seeds(name)
        truth = np.bincount(lab, weights=mc_activation(g, seeds, MC_RUNS, 12345, n_threads=4),
                            minlength=sizes.size)
        th = theta_opt(g)
        print(f"{name}: n={g.n} J={sizes.size} theta={th}", flush=True)
        for r in range(REPS):
            strat = RRCollection(g, th, strata=lab, seed=100 + r)
            unif = RRCollection(g, strat.size, strata=None, seed=500 + r)
            for kind, rr in (("stratified", strat), ("uniform", unif)):
                _, (est,) = rr.estimate(seeds, [lab])
                roots = np.bincount(lab[rr.root], minlength=sizes.size)
                for j in range(sizes.size):
                    rows.append(dict(model=MODEL, dataset=name, comm=j, size=int(sizes[j]), theta=rr.size,
                                     kind=kind, rep=r, roots=int(roots[j]), est=float(est[j]),
                                     truth=float(truth[j])))
    out = pd.DataFrame(rows)
    out.to_csv(f"{RESULTS}/stratified_error.csv", index=False)
    print(f"saved {RESULTS}/stratified_error.csv ({len(out)} rows)")


if __name__ == "__main__":
    main(sys.argv[1:] or DATASETS)
