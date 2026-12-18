"""Shared helpers of the DASIM API: cached graphs/samples, the method table and result loading.

Everything here calls the same code in src/ that the batch experiments use (experiments/common.py),
so a live run with the same parameters reproduces the stored results up to sampling noise.
"""
from __future__ import annotations

import os
import sys
import threading
from collections import OrderedDict

os.environ.setdefault("DASIM_SAMPLING_THREADS", "4")   # parallelism only; the live server must not saturate the machine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import config as cfg  # noqa: E402
from src import graphs  # noqa: E402
from src import methods  # noqa: E402
from src.ris import RRCollection  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
DATASETS = cfg.DATASET_KEYS

_lock = threading.Lock()
_cache: OrderedDict = OrderedDict()


def _memo(key, fn, keep: int = 6):
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    val = fn()
    with _lock:
        _cache[key] = val
        while len(_cache) > keep:
            _cache.popitem(last=False)
    return val


def get_graph(name: str, model: str, p_ic: float | None = None):
    p_ic = cfg.DIFFUSION.p_ic if p_ic is None else p_ic
    return _memo(("g", name, model, p_ic), lambda: graphs.load(name, model, p_ic), keep=4)


def get_labels(name: str, model: str, p_ic: float | None = None, resolution: float = 1.0):
    g = get_graph(name, model, p_ic)
    return _memo(("lab", name, resolution),
                 lambda: graphs.communities(g, resolution=resolution, min_frac=cfg.DATASET_BY_KEY[name]["min_frac"]))


def get_rr(name: str, model: str, theta: int, seed: int, p_ic: float | None = None, check: bool = True):
    """Optimisation sample R_tr (+ independent check sample R_val used to measure spread when lambda is
    chosen by the spread budget)."""
    p_ic = cfg.DIFFUSION.p_ic if p_ic is None else p_ic

    def build():
        g, lab = get_graph(name, model, p_ic), get_labels(name, model, p_ic)
        rr = RRCollection(g, theta, strata=lab, seed=seed)
        rr.check = RRCollection(g, theta, strata=lab, seed=seed + cfg.SAMPLING.check_seed_offset) if check else None
        return rr
    return _memo(("rr", name, model, p_ic, theta, seed, check), build, keep=3)


def get_eval(name: str, model: str, theta_eval: int, p_ic: float | None = None, seed: int | None = None):
    p_ic = cfg.DIFFUSION.p_ic if p_ic is None else p_ic
    seed = cfg.SAMPLING.eval_seed if seed is None else seed

    def build():
        g, lab = get_graph(name, model, p_ic), get_labels(name, model, p_ic)
        th, mps = cfg.eval_spec(model, theta_eval, int(lab.max()) + 1, live=True, theta_eval=theta_eval)
        return RRCollection(g, th, strata=lab, min_per_stratum=mps, seed=seed)
    return _memo(("ev", name, model, p_ic, theta_eval, seed), build, keep=2)


run_method = methods.run


def read_csv_rows(name: str):
    """results/<name>.csv as (columns, rows); the bulky 'seeds' column is dropped."""
    import pandas as pd
    path = os.path.join(RESULTS, f"{name}.csv")
    if not os.path.isfile(path):
        return None
    df = pd.read_csv(path)
    df = df.drop(columns=[c for c in ("seeds",) if c in df.columns])
    df = df.astype(object).where(df.notna(), None)
    return list(df.columns), df.values.tolist()
