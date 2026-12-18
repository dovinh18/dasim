"""Diversity-aware objective.

    F_lambda(S) = (1 - lambda) * sigma(S) / n
                + lambda * sum_q w_q * sum_j c_qj * h( sigma_qj(S) / |C_qj| )

sigma      : expected spread (IC model)
sigma_qj   : expected number of activated nodes in community j of partition q
h          : non-decreasing concave utility with h(0) = 0, h(1) = 1
c_qj       : community coefficients, 'uniform' (1/J_q) or 'size' (|C_qj|/n)

With h linear and c = 'size' the diversity term equals sigma/n, i.e. CC-DIM
(Guo et al. 2024) with equal coefficients collapses to plain IM. With h linear
and c = 'uniform' we obtain the CC-DIM variant that up-weights small
communities. A concave h gives diminishing returns *inside* each community.

Monotone + submodular: sigma_qj is monotone submodular (coverage in every
live-edge realisation), h is concave non-decreasing, so h(sigma_qj) is
monotone submodular; non-negative sums preserve both properties.
"""
from __future__ import annotations

import numpy as np
from . import config as cfg


def make_h(kind: str, eps: float = cfg.OBJECTIVE.eps, tau: float = cfg.OBJECTIVE.tau, alpha: float = cfg.OBJECTIVE.alpha):
    if kind == "linear":
        return lambda x: x
    if kind == "log":
        z = np.log1p(1.0 / eps)
        return lambda x: np.log1p(x / eps) / z
    if kind == "sat":
        return lambda x: np.minimum(x, tau) / tau
    if kind == "power":
        # isoelastic welfare u^alpha / alpha (Rahmattalabi et al., AAAI 2021), alpha < 1, alpha != 0,
        # shifted by eps so that h(0) = 0 is finite for alpha < 0, rescaled to h(1) = 1
        lo, hi = eps ** alpha, (1 + eps) ** alpha
        return lambda x: ((x + eps) ** alpha - lo) / (hi - lo)
    raise ValueError(kind)


def make_dh(kind: str, eps: float = cfg.OBJECTIVE.eps, tau: float = cfg.OBJECTIVE.tau, alpha: float = cfg.OBJECTIVE.alpha):
    """A supergradient of h (the derivative where it exists): h(y) <= h(x) + dh(x) (y - x) for all y,
    which is what the tangent upper bound of certify.py needs."""
    if kind == "linear":
        return lambda x: np.ones_like(np.asarray(x, float))
    if kind == "log":
        z = np.log1p(1.0 / eps)
        return lambda x: 1.0 / ((x + eps) * z)
    if kind == "sat":
        return lambda x: (np.asarray(x) < tau) / tau
    if kind == "power":
        lo, hi = eps ** alpha, (1 + eps) ** alpha
        return lambda x: alpha * (x + eps) ** (alpha - 1) / (hi - lo)
    raise ValueError(kind)


class Objective:
    def __init__(self, n: int, lam: float, h: str = "log", partitions=(), weights=None,
                 coef: str = cfg.OBJECTIVE.coef, sigma_ref: float | None = None, div_ref: float = 1.0, **h_kw):
        """sigma_ref / div_ref rescale the two terms (default n and 1). Setting them to the values
        reached by greedy with budget k (see algorithms.scale_free) makes lambda scale-free."""
        self.n, self.lam, self.h_name = n, lam, h
        self.sigma_ref = float(sigma_ref or n)
        self.div_ref = float(div_ref)
        self.h = make_h(h, **h_kw)
        self.dh = make_dh(h, **h_kw)
        partitions = list(partitions)
        weights = weights if weights is not None else [1.0 / max(1, len(partitions))] * len(partitions)
        self.partitions = partitions
        sizes, coefs, self.offsets = [], [], [0]
        for lab, wq in zip(partitions, weights):
            sz = np.bincount(lab).astype(float)
            c = np.full(sz.size, 1.0 / sz.size) if coef == "uniform" else sz / n
            c[sz == 0] = 0.0
            sizes.append(np.maximum(sz, 1.0))
            coefs.append(wq * c)
            self.offsets.append(self.offsets[-1] + sz.size)
        self.sizes = np.concatenate(sizes) if sizes else np.zeros(0)
        self.coef = np.concatenate(coefs) if coefs else np.zeros(0)
        self.K = self.sizes.size

    def label_matrix(self, roots: np.ndarray) -> np.ndarray:
        """Global community id (with partition offsets) of each RR root: shape (Q, len(roots))."""
        return np.stack([lab[roots] + off for lab, off in zip(self.partitions, self.offsets)]) \
            if self.partitions else np.zeros((0, roots.size), np.int64)

    @property
    def w_sigma(self) -> float:
        return (1 - self.lam) / self.sigma_ref

    @property
    def w_div(self) -> float:
        return self.lam / self.div_ref

    def value(self, sigma: float, s: np.ndarray) -> float:
        return self.w_sigma * sigma + self.w_div * self.diversity(s)

    def diversity(self, s: np.ndarray) -> float:
        return float(np.dot(self.coef, self.h(s / self.sizes))) if self.K else 0.0

    def gain(self, s: np.ndarray, dsigma: float, ds: np.ndarray) -> float:
        g = self.w_sigma * dsigma
        if self.lam > 0 and self.K:
            nz = ds > 0
            if nz.any():
                x0 = s[nz] / self.sizes[nz]
                g += self.w_div * float(np.dot(self.coef[nz], self.h(x0 + ds[nz] / self.sizes[nz]) - self.h(x0)))
        return g

    def concat(self, parts: list[np.ndarray]) -> np.ndarray:
        out = np.zeros(self.K)
        for p, a, b in zip(parts, self.offsets[:-1], self.offsets[1:]):
            out[a:a + p.size] = p[: b - a]
        return out
