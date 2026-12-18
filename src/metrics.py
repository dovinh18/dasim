"""Evaluation of a seed set on the independent evaluation sample R_te."""
from __future__ import annotations

import numpy as np

from . import config as cfg
from .objective import make_h


def summarize(sigma: float, s: np.ndarray, sizes: np.ndarray, n: int, reach_thr: float = cfg.OBJECTIVE.reach_threshold,
              seeds_in: np.ndarray | None = None) -> dict:
    """seeds_in[j] = number of seeds inside community j (used to count only users reached by diffusion)."""
    cov = s / np.maximum(sizes, 1)
    spread_in = s if seeds_in is None else s - seeds_in
    valid = sizes > 0
    cov = cov[valid]
    J = cov.size
    return dict(
        spread=sigma,
        spread_frac=sigma / n,
        reached=int((cov >= reach_thr).sum()),          # communities with >= 5% members activated
        reached_frac=float((cov >= reach_thr).mean()),
        reached_any=int((s[valid] >= 1.0).sum()),       # >= 1 expected activated member (seeds included)
        reached_spread=int((spread_in[valid] >= 1.0 - 1e-9).sum()),  # >= 1 expected member reached by diffusion
        min_cov=float(cov.min()),
        mean_cov=float(cov.mean()),
        p10_cov=float(np.quantile(cov, 0.1)),
        jain=float(cov.sum() ** 2 / (J * (cov ** 2).sum())) if (cov > 0).any() else 0.0,
        div_log=float(make_h("log")(cov).mean()),
        div_linear=float(cov.mean()),
    )


def overlap_metrics(eval_rr, seeds, sigma: float, labels: np.ndarray) -> dict:
    """Overlap between the user sets reached by different seeds.
    overlap    = 1 - sigma(S) / sum_s sigma({s}): share of the seeds' individual reach that is
                 duplicated (0 = disjoint reach, close to 1 = the seeds reach the same users);
    seed_comms = number of distinct communities that contain at least one seed."""
    indiv = sum(float(eval_rr.weight[eval_rr.rr_of(v)].sum()) for v in seeds)
    return dict(overlap=1.0 - sigma / indiv if indiv > 0 else 0.0,
                seed_comms=int(np.unique(labels[np.asarray(seeds, np.int64)]).size) if len(seeds) else 0)


def evaluate_rr(eval_rr, seeds, labels: np.ndarray, **kw) -> dict:
    """Metrics of a seed set on an independent sample; the seeds themselves are stored too
    (space separated) so that new metrics can be computed later without re-running the selection."""
    sigma, (s,) = eval_rr.estimate(seeds, [labels])
    J = s.size
    seeds_in = np.bincount(labels[np.asarray(seeds, np.int64)], minlength=J) if len(seeds) else np.zeros(J)
    return {**summarize(sigma, s, np.bincount(labels, minlength=J), eval_rr.n, seeds_in=seeds_in, **kw),
            **overlap_metrics(eval_rr, seeds, sigma, labels), "seeds": " ".join(map(str, seeds))}

