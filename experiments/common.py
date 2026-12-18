"""Shared configuration for all experiments.

The diffusion model is chosen with the environment variable DIFF_MODEL:
  Both settings are the Independent Cascade (IC) model; they differ only in edge probabilities:
  wc (default) : IC with Weighted Cascade weights, p_uv = 1/indeg(v)   (as in CC-DIM, Guo et al. 2024)
  ic           : IC with uniform p_uv = 0.01               (Kempe et al. 2003; Chen et al. 2009)
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

from src import config as cfg  # noqa: E402
from src import graphs  # noqa: E402
from src import methods as methods_mod  # noqa: E402
from src.ris import RRCollection  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(RESULTS, "figures")
os.makedirs(FIGURES, exist_ok=True)

# Every value below comes from src/config.py (override with DASIM_* environment variables).
MODEL = os.environ.get("DIFF_MODEL", "wc")
P_IC = cfg.DIFFUSION.p_ic
DATASETS = cfg.DATASET_KEYS
MIN_FRAC = cfg.MIN_FRAC               # dissolve Louvain communities smaller than this fraction of n
LAMBDA = cfg.LAMBDA.lambda_side       # fixed lambda for the side experiments (sensitivity, robustness, reuse)
BETA = cfg.LAMBDA.beta_main           # main setting: spread budget, lambda chosen so that <= 5% of IM's spread is given up
BETA2 = cfg.LAMBDA.beta_alt           # second operating point reported in the main table
K_LIST = list(cfg.EXPERIMENT.k_list)
REPEATS = cfg.EXPERIMENT.repeats


def theta_opt(g) -> int:
    return cfg.theta_opt(g.model, g.n)


def setup(name: str, seed: int = 0, theta: int | None = None):
    """Graph, communities and the optimisation sample R_tr of one repeat. R_tr carries `rr.check`, an
    independent sample of the same size (R_val) used only to measure spread when lambda is chosen by the
    spread budget; the evaluation sample R_te (eval_sample) is a third, independent one."""
    g = graphs.load(name, MODEL, P_IC)
    lab = graphs.communities(g, min_frac=MIN_FRAC.get(name, 0.0))
    th = theta or theta_opt(g)
    rr = RRCollection(g, th, strata=lab, seed=seed)
    rr.check = RRCollection(g, th, strata=lab, seed=seed + cfg.SAMPLING.check_seed_offset)
    return g, lab, rr


def eval_sample(g, lab, seed: int = cfg.SAMPLING.eval_seed):
    """Independent, larger sample used only for evaluation. Under IC(0.01) coverage fractions are
    small, so more RR sets per community are needed for a stable estimate of sigma_j."""
    th, mps = cfg.eval_spec(g.model, theta_opt(g))
    return RRCollection(g, th, strata=lab, min_per_stratum=mps, seed=seed)


# method name (as stored in results/*.csv) -> callable(g, lab, rr, k, seed) -> result dict
# lambda-based objectives use the scale-free normalisation and choose lambda by the spread budget BETA.
METHODS = {m["stored"]: (lambda g, lab, rr, k, s, key=m["key"]: methods_mod.run(key, g, lab, rr, k, s, beta=BETA))
           for m in cfg.METHODS}


def save_config_snapshot(note: str = "") -> str:
    """Record the parameters in force next to the results (results/config_snapshot.json), so the web UI can
    tell whether the current configuration still matches the stored CSVs."""
    import json
    import time
    snap = dict(fingerprint=cfg.fingerprint(), saved=time.strftime("%Y-%m-%d %H:%M:%S"), note=note,
                values=cfg.public_config()["values"])
    path = os.path.join(RESULTS, "config_snapshot.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    return path


def out(name: str) -> str:
    """Result path tagged with the diffusion model, e.g. results/main_wc.csv."""
    return os.path.join(RESULTS, f"{name}_{MODEL}.csv")


def part(name: str, dataset: str) -> str:
    """Per-dataset partial result, so that datasets can run in parallel (see merge_parts.py)."""
    os.makedirs(os.path.join(RESULTS, "parts"), exist_ok=True)
    return os.path.join(RESULTS, "parts", f"{name}_{MODEL}_{dataset}.csv")
