"""Robustness to detected communities.

In practice the true groups are unknown and must be detected. We optimise with
Louvain communities (3 random seeds x 3 resolutions) and evaluate diversity on
the ground-truth groups (email-Eu-core: 42 departments).
Output: results/robustness.csv, results/robustness_partitions.csv
"""
import sys

import pandas as pd
from sklearn.metrics import normalized_mutual_info_score as nmi

from common import RESULTS, cfg, eval_sample

from src import graphs
from src.algorithms import celf_rr, comm_quota, scale_free
from src.metrics import evaluate_rr
from src.objective import Objective
from src.ris import RRCollection

KS = list(cfg.EXPERIMENT.robust_ks)
RESOLUTIONS = list(cfg.EXPERIMENT.robust_resolutions)
LOUVAIN_SEEDS = list(cfg.EXPERIMENT.robust_louvain_seeds)
REPEATS = cfg.EXPERIMENT.robustness_repeats


def main(name="email-eu-core"):
    g = graphs.load(name)
    gt = g.ground_truth
    louv = {(r, s): graphs.louvain(g, r, s) for r in RESOLUTIONS for s in LOUVAIN_SEEDS}
    info = [dict(resolution=r, seed=s, J=int(l.max() + 1), nmi=nmi(gt, l)) for (r, s), l in louv.items()]
    pd.DataFrame(info).to_csv(f"{RESULTS}/robustness_partitions.csv", index=False)
    print(pd.DataFrame(info).groupby("resolution")[["J", "nmi"]].mean().round(3), flush=True)
    ev = eval_sample(g, gt)
    theta = cfg.theta_opt(g.model, g.n)
    rows = []
    for rep in range(REPEATS):
        rr_gt = RRCollection(g, theta, strata=gt, seed=rep)
        rr_lv = {key: RRCollection(g, theta, strata=l, seed=100 * rep + i) for i, (key, l) in enumerate(louv.items())}
        for k in KS:
            runs = [("CELF-IM", "-", None, celf_rr(rr_gt, Objective(g.n, 0.0), k)),
                    ("DA-log", "truth (oracle)", None, celf_rr(rr_gt, scale_free(rr_gt, k, 0.5, "log", [gt]), k))]
            for (r, s), l in louv.items():
                rr = rr_lv[(r, s)]
                runs.append(("DA-log", "louvain", r, celf_rr(rr, scale_free(rr, k, 0.5, "log", [l]), k)))
                runs.append(("CC-DIM-linear", "louvain", r, celf_rr(rr, scale_free(rr, k, 0.5, "linear", [l]), k)))
                runs.append(("Comm-Quota", "louvain", r, comm_quota(rr, l, k)))
            for r in RESOLUTIONS:
                parts = [louv[(r, s)] for s in LOUVAIN_SEEDS]
                runs.append(("DA-log", "composite (3 seeds)", r,
                             celf_rr(rr_lv[(r, 0)], scale_free(rr_lv[(r, 0)], k, 0.5, "log", parts), k)))
            parts = list(louv.values())
            runs.append(("DA-log", "composite (multi-resolution)", None,
                         celf_rr(rr_lv[(RESOLUTIONS[-1], 0)], scale_free(rr_lv[(RESOLUTIONS[-1], 0)], k, 0.5, "log", parts), k)))
            for method, part, res_, out in runs:
                rows.append(dict(dataset=name, k=k, rep=rep, method=method, partition=part, resolution=res_,
                                 **evaluate_rr(ev, out["seeds"], gt)))
        print(f"  rep={rep} done", flush=True)
    pd.DataFrame(rows).to_csv(f"{RESULTS}/robustness.csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
