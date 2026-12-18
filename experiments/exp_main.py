"""Main comparison: all methods x datasets x budgets k, REPEATS independent RR samples.
lambda-based methods choose lambda by the spread budget BETA (common.py); the chosen value is stored.

Output: results/main_<model>.csv (one row per dataset, method, k, repeat).
Usage:  DIFF_MODEL=wc|ic python experiments/exp_main.py [dataset ...]
"""
import sys
import time

import pandas as pd

from common import DATASETS, K_LIST, METHODS, MODEL, REPEATS, eval_sample, part, save_config_snapshot, setup

from src.metrics import evaluate_rr

BUDGETED = {"CC-DIM-linear", "DA-sat (ours)", "DA-log (ours)", "DA-log b=10% (ours)"}   # also use the check sample
RIS_BASED = {"CELF-IM", "Comm-Quota", "Maximin (Tsang'19)", "Welfare a=0.5 (Rahm.'21)",
             "Welfare a=-2 (Rahm.'21)"} | BUDGETED


def main(datasets):
    save_config_snapshot("exp_main")
    for name in datasets:
        rows = []
        ev = None
        for rep in range(REPEATS):
            g, lab, rr = setup(name, seed=rep)
            ev = ev or eval_sample(g, lab)
            print(f"[{MODEL}/{name}] rep={rep} n={g.n} J={lab.max() + 1} theta={rr.size} "
                  f"gen={rr.gen_time:.2f}s", flush=True)
            for k in K_LIST:
                for mname, fn in METHODS.items():
                    res = fn(g, lab, rr, k, rep)
                    m = evaluate_rr(ev, res["seeds"], lab)
                    total = res["time"] + (rr.gen_time if mname in RIS_BASED else 0.0)                         + (rr.check.gen_time if mname in BUDGETED else 0.0)
                    rows.append(dict(model=MODEL, dataset=name, method=mname, k=k, rep=rep,
                                     time_select=res["time"], time_total=total, evals=res.get("evals", 0),
                                     lam=res.get("lam", float("nan")), **m))
        pd.DataFrame(rows).to_csv(part("main", name), index=False)


if __name__ == "__main__":
    t = time.time()
    main(sys.argv[1:] or DATASETS)
    print(f"total {time.time() - t:.1f}s")
