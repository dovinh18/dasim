"""Seed-selection methods behind one entry point; the list, labels and parameters come from config.METHODS.

Used by the batch experiments (experiments/common.METHODS) and by the web API, so a method means the
same thing in both.
"""
from __future__ import annotations

import time

from . import config as cfg
from .algorithms import (budget_lambda, celf_rr, comm_quota, comm_round_robin, degree_seeds, imm,
                         maximin_saturate, pagerank_seeds, random_seeds, scale_free)
from .objective import Objective


def run(key: str, g, lab, rr, k: int, seed: int = 0, *, beta: float | None = None, lam: float | None = None,
        eps: float | None = None, tau: float | None = None, imm_eps: float | None = None) -> dict:
    """Run the method `key` (config.METHOD_BY_KEY) and return the algorithm's result dict
    (`seeds`, `time`, `evals`, and for lambda-methods `lam`/`obj`).

    beta / lam : spread budget or fixed lambda for lambda-methods (lam wins when given)
    eps / tau  : parameters of h = log / h = sat (default config.OBJECTIVE)"""
    spec = cfg.METHOD_BY_KEY[key]
    kind = spec["kind"]
    if kind == "random":
        return random_seeds(g.n, k, seed)
    if kind == "degree":
        return degree_seeds(g, k)
    if kind == "pagerank":
        return pagerank_seeds(g, k)
    if kind == "imm":
        return imm(g, k, eps=cfg.ALGO.imm_eps if imm_eps is None else imm_eps, ell=cfg.ALGO.imm_ell, seed=seed)
    if kind == "celf":
        return celf_rr(rr, Objective(g.n, 0.0), k)
    if kind == "roundrobin":
        return comm_round_robin(g, lab, k)
    if kind == "quota":
        return comm_quota(rr, lab, k)
    if kind == "maximin":
        return maximin_saturate(rr, lab, k)
    if kind == "welfare":
        alpha = cfg.OBJECTIVE.welfare_alphas[spec["alpha_index"]]
        return celf_rr(rr, Objective(g.n, 1.0, "power", [lab], coef="size", alpha=alpha), k)
    if kind == "lambda":
        h = spec["h"]
        kw = {"eps": cfg.OBJECTIVE.eps if eps is None else eps} if h == "log" else \
             {"tau": cfg.OBJECTIVE.tau if tau is None else tau} if h == "sat" else {}
        if lam is not None:
            t0 = time.perf_counter()
            obj = scale_free(rr, k, lam, h, [lab], **kw)
            res = celf_rr(rr, obj, k)
            res.update(lam=lam, time=time.perf_counter() - t0, obj=obj)
            return res
        return budget_lambda(rr, k, h, [lab], cfg.beta_of(spec, beta), check=rr.check, **kw)
    raise ValueError(f"unknown method kind {kind!r}")
