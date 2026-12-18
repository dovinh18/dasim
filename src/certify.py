"""A-posteriori approximation certificates for a greedy solution of F_lambda.

Theorem 2 gives (1 - 1/e) OPT - 2 kappa eta, a worst-case bound that needs far more RR sets than we use.
The certificates below are computed from the data, at the sample size actually used.

Setting. Strata = communities, so on any stratified sample F(S) = sum_j g_j(p_j(S)), where p_j is the
coverage of community j and g_j(p) = w_sigma |C_j| p + w_div c_j h(p) is concave and non-decreasing.

Tangent surrogate. For anchors a in [0,1]^J and slopes beta_j = g_j'(a_j), concavity gives
    F(S) <= C0(a) + Phi_a(S),   C0(a) = sum_j g_j(a_j) - beta_j a_j,   Phi_a(S) = sum_j beta_j p_j(S),
and Phi_a is a weighted coverage function (on a sample: sum of v_i over RR sets i hit by S).

LP-dual bound for weighted coverage. For any t in [0,1]^m (m RR sets, value v_i each),
    max_{|S|<=k} Phi(S) <= U(t) = sum_i v_i (1 - t_i) + (sum of the k largest Y_u),  Y_u = sum_{i ∋ u} v_i t_i,
because U(t) is the objective of a feasible dual solution of the LP relaxation of max coverage.
t_i = 1 - [i covered by A] gives back the online bound f(A) + top-k marginal gains (Leskovec et al.
2007); minimising over t (projected subgradient) gives the LP bound, which accounts for overlap.
Minimising over the anchors as well gives the LP relaxation of the concave problem.

1. sample certificate (deterministic): OPT_R_tr <= min_{a,t} [C0(a) + U_R_tr(t; a)], ratio F_R_tr(S_g) / bound.
2. certificate for the TRUE objective (probability >= 1 - delta, conditional on R_tr):
   the anchors found on R_tr are fixed, then on the independent sample R_te
     UB:  OPT <= C0 + Phi(S_Phi), S_Phi the (fixed) maximiser of the true Phi;
          one-sided Bernstein for the fixed set S_Phi: Phi <= U + 4ab/3 + sqrt(16a^2b^2/9 + 2abU),
          U = min_t U_R_te(t) >= Phi_R_te(S_Phi), b = max_i v_i, a = ln(2/delta)
     LB:  X_j ~ Bin(theta_j, p_j(S_g)); Clopper-Pearson lower limits at level delta/(2J) each,
          F(S_g) >= sum_j g_j(p_j^-)
   ratio = LB / UB:  F(S_g) >= ratio * OPT.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit
from scipy import stats

from . import config as cfg
from .algorithms import _delta, _initial_gains


@njit(cache=True)
def _node_load(ptr, nodes, w, n):
    """Y_u = sum of w_i over the RR sets i that contain u."""
    Y = np.zeros(n)
    for i in range(ptr.size - 1):
        wi = w[i]
        if wi != 0.0:
            for e in range(ptr[i], ptr[i + 1]):
                Y[nodes[e]] += wi
    return Y


@njit(cache=True)
def _hits(ptr, nodes, is_top):
    """c_i = |R_i ∩ top-k|."""
    c = np.zeros(ptr.size - 1)
    for i in range(ptr.size - 1):
        cnt = 0
        for e in range(ptr[i], ptr[i + 1]):
            if is_top[nodes[e]]:
                cnt += 1
        c[i] = cnt
    return c


def online_bound(rr, obj, seeds, k: int) -> float:
    """min_i [ F(S_i) + top-k marginal gains w.r.t. S_i ] over the prefixes of `seeds` (on rr)."""
    L = obj.label_matrix(rr.root)
    covered = np.zeros(rr.size, bool)
    s, sigma, ub = np.zeros(obj.K), 0.0, math.inf
    for i in range(len(seeds) + 1):
        g = _initial_gains(rr, obj, L, covered if i else None, s)
        ub = min(ub, obj.value(sigma, s) + float(np.partition(g, -k)[-k:].sum()))
        if i < len(seeds):
            ids, dsig, ds = _delta(rr, obj, L, seeds[i], covered)
            covered[ids] = True
            sigma += dsig
            s += ds
    return ub


class _Concave:
    """g_j(p) = w_sigma |C_j| p + w_div c_j h(p) for every community j, with its slope."""

    def __init__(self, obj, labels):
        self.size = np.bincount(labels).astype(float)
        self.obj = obj
        self.coef = obj.coef if obj.K else np.zeros(self.size.size)

    def g(self, p):
        out = self.obj.w_sigma * self.size * p
        return out + self.obj.w_div * self.coef * self.obj.h(p) if self.obj.K else out

    def dg(self, p):
        out = self.obj.w_sigma * self.size
        return out + self.obj.w_div * self.coef * self.obj.dh(p) if self.obj.K else out + 0 * p

    def tangent(self, a):
        beta = self.dg(a)
        return beta, float((self.g(a) - beta * a).sum())


def _lp_dual(rr, comm, theta_j, G: _Concave, a0, t0, k: int, iters: int, move_anchor: bool,
             eta0: float = 0.2, rho: float = 0.02, patience: int = 60):
    """min over t (and over the anchors if move_anchor) of C0(a) + U(t; a). Returns (bound, C0, U, a).
    Projected subgradient; stops early after `patience` steps without improvement. Every iterate is a
    valid bound, so stopping early only makes the bound looser, never wrong."""
    a, t = a0.copy(), t0.astype(float)
    best = (math.inf, 0.0, 0.0, a.copy())
    since = 0
    for it in range(iters):
        beta, C0 = G.tangent(a)
        v = beta[comm] / theta_j[comm]
        Y = _node_load(rr.ptr, rr.nodes, v * t, rr.n)
        top = np.argpartition(Y, -k)[-k:]
        U = float((v * (1 - t)).sum() + Y[top].sum())
        if C0 + U < best[0] * (1 - 1e-7):
            best, since = (C0 + U, C0, U, a.copy()), 0
        else:
            since += 1
            if since >= patience:
                break
        is_top = np.zeros(rr.n, np.bool_)
        is_top[top] = True
        c = _hits(rr.ptr, rr.nodes, is_top)
        if move_anchor:                     # d bound / d beta_j = 0  <=>  a_j = LP coverage of community j
            q = np.bincount(comm, weights=1 - t + t * c, minlength=a.size) / theta_j
            a = np.clip((1 - rho) * a + rho * q, 0.0, 1.0)
        t = np.clip(t - eta0 / math.sqrt(it + 1) * (c - 1), 0.0, 1.0)
    return best


def certificate(rr_tr, rr_te, obj, seeds, k: int, labels: np.ndarray, delta: float = cfg.CERT.delta,
                iters1: int = cfg.CERT.iters1, iters2: int = cfg.CERT.iters2) -> dict:
    """Sample certificate on rr_tr and certified ratio F(S_g)/OPT for the true objective (see docstring).
    rr_tr: optimisation sample (S_g was computed on it); rr_te: independent sample; both stratified by labels."""
    if obj.K:
        assert len(obj.partitions) == 1 and np.array_equal(obj.partitions[0], labels)
    G = _Concave(obj, labels)
    J = G.size.size

    # --- R_tr: sample problem
    comm1 = labels[rr_tr.root]
    th1 = np.bincount(comm1, minlength=J).astype(float)
    cov1 = rr_tr.covered(seeds)
    a1 = np.bincount(comm1[cov1], minlength=J) / th1                    # coverage of S_g on R_tr
    f1 = float(G.g(a1).sum())
    online1 = online_bound(rr_tr, obj, seeds, k)
    bound1, _, _, a_star = _lp_dual(rr_tr, comm1, th1, G, a1, ~cov1, k, iters1, move_anchor=obj.K > 0)

    # --- R_te: true objective, anchors fixed by R_tr
    comm2 = labels[rr_te.root]
    th2 = np.bincount(comm2, minlength=J).astype(float)
    cov2 = rr_te.covered(seeds)
    _, C0, U, _ = _lp_dual(rr_te, comm2, th2, G, a_star, ~cov2, k, iters2, move_anchor=False)
    beta, _ = G.tangent(a_star)
    b, la = float((beta[comm2] / th2[comm2]).max()), math.log(2 / delta)
    UB = C0 + U + 4 * la * b / 3 + math.sqrt(16 * la ** 2 * b ** 2 / 9 + 2 * la * b * U)
    X = np.bincount(comm2[cov2], minlength=J).astype(float)
    p_lo = np.where(X > 0, stats.beta.ppf(delta / (2 * J), np.maximum(X, 1), th2 - X + 1), 0.0)
    LB = float(G.g(p_lo).sum())
    return dict(sample_ratio=f1 / bound1, sample_ratio_online=f1 / online1, cert_ratio=LB / UB,
                cert_lb=LB, cert_ub=UB, plugin_r2=float(G.g(X / th2).sum()), lp_r2=C0 + U)
