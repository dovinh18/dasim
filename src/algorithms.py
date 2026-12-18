"""Seed-selection algorithms.

RIS-based (fast, used on all datasets):
    celf_rr      lazy greedy (CELF, Leskovec et al. 2007) on an RRCollection
    greedy_rr    plain greedy on an RRCollection (re-evaluates every node)
    imm          IMM (Tang et al. 2015) for plain IM
Monte Carlo (small graphs only):
    greedy_mc    plain greedy hill-climbing (Kempe et al. 2003)
    celf_mc      CELF with Monte Carlo estimates
Heuristics / community strategies:
    random_seeds, degree_seeds, pagerank_seeds, comm_quota, comm_round_robin
"""
from __future__ import annotations

import heapq
import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import scipy.sparse as sp

from . import config as cfg
from .objective import Objective
from .ris import RRCollection
from .sampling import mc_activation


# ----------------------------------------------------------------------------- RIS
def _incidence(rr: RRCollection, L: np.ndarray, covered=None, K: int = 0):
    """dsig[v] = weighted #RR sets (not yet covered) containing v;
    M[v, j] = the same restricted to RR sets rooted in community j."""
    ent = np.arange(rr.nodes.size) if covered is None else np.flatnonzero(~covered[rr.rr_of_entry])
    rid = rr.rr_of_entry[ent]
    nodes = rr.nodes[ent]
    w = rr.weight[rid]
    dsig = np.bincount(nodes, weights=w, minlength=rr.n)
    M = None
    if K:
        Q = L.shape[0]
        M = sp.coo_matrix((np.tile(w, Q), (np.tile(nodes, Q), L[:, rid].ravel())), shape=(rr.n, K)).tocsr()
        M.sum_duplicates()
    return dsig, M


def _initial_gains(rr: RRCollection, obj: Objective, L: np.ndarray, covered=None, s=None):
    """Marginal gain of every node w.r.t. the current (covered, s) state, vectorised.
    With nothing covered the incidence structure does not depend on lambda or h,
    so it is cached on the RR sample and shared by a whole lambda sweep."""
    if covered is None:
        key = (tuple(id(p) for p in obj.partitions), obj.K)
        cache = rr.__dict__.setdefault("_incidence_cache", {})
        if key not in cache:
            cache[key] = _incidence(rr, L, None, obj.K)
        dsig, M = cache[key]
    else:
        dsig, M = _incidence(rr, L, covered, obj.K)
    gain = obj.w_sigma * dsig
    if obj.lam > 0 and obj.K:
        M = M.copy()
        col = M.indices
        s0 = np.zeros(obj.K) if s is None else s
        x0 = s0[col] / obj.sizes[col]
        M.data = obj.coef[col] * (obj.h(x0 + M.data / obj.sizes[col]) - obj.h(x0))
        gain += obj.w_div * np.asarray(M.sum(axis=1)).ravel()
    return gain


def _delta(rr, obj, L, v, covered):
    ids = rr.rr_of(v)
    ids = ids[~covered[ids]]
    w = rr.weight[ids]
    ds = np.bincount(L[:, ids].ravel(), weights=np.tile(w, L.shape[0]), minlength=obj.K) \
        if obj.K else np.zeros(0)
    return ids, float(w.sum()), ds


def celf_rr(rr: RRCollection, obj: Objective, k: int, candidates=None, quota=None):
    """CELF lazy greedy. quota = (labels, max_per_community) -> partition matroid."""
    t0 = time.perf_counter()
    L = obj.label_matrix(rr.root)
    covered = np.zeros(rr.size, bool)
    s, sigma = np.zeros(obj.K), 0.0
    g0 = _initial_gains(rr, obj, L)
    evals = rr.n
    cand = np.arange(rr.n) if candidates is None else np.asarray(candidates)
    heap = [(-g0[v], int(v), 0) for v in cand]
    heapq.heapify(heap)
    used = None if quota is None else np.zeros(quota[1].size, np.int64)
    seeds, trace = [], []
    while heap and len(seeds) < k:
        negg, v, it = heapq.heappop(heap)
        if used is not None and used[quota[0][v]] >= quota[1][quota[0][v]]:
            continue
        if it == len(seeds):
            ids, dsig, ds = _delta(rr, obj, L, v, covered)
            covered[ids] = True
            sigma += dsig
            s += ds
            seeds.append(v)
            if used is not None:
                used[quota[0][v]] += 1
            trace.append(obj.value(sigma, s))
            continue
        _, dsig, ds = _delta(rr, obj, L, v, covered)
        evals += 1
        heapq.heappush(heap, (-obj.gain(s, dsig, ds), v, len(seeds)))
    return dict(seeds=seeds, time=time.perf_counter() - t0, evals=evals, trace=trace)


def scale_refs(rr: RRCollection, k: int, h: str, partitions, **kw):
    """(sigma_IM_k, D_k): spread of greedy IM and diversity of greedy-on-diversity, budget k.
    They do not depend on lambda, so a whole lambda sweep needs them only once."""
    s_ref = rr.estimate(celf_rr(rr, Objective(rr.n, 0.0), k)["seeds"])[0]
    dobj = Objective(rr.n, 1.0, h, partitions, **kw)
    _, parts = rr.estimate(celf_rr(rr, dobj, k)["seeds"], dobj.partitions)
    return max(s_ref, 1e-12), max(dobj.diversity(dobj.concat(parts)), 1e-12)


def scale_free(rr: RRCollection, k: int, lam: float, h: str, partitions, refs=None, **kw) -> Objective:
    """Objective whose two terms are rescaled by what greedy reaches with budget k:
        F = (1-lam) * sigma(S)/sigma_IM_k  +  lam * D(S)/D_k
    so lambda means the same thing on every network and diffusion model. Constants do not
    affect monotonicity or submodularity. Costs two extra CELF runs on the same sample."""
    s_ref, d_ref = refs or scale_refs(rr, k, h, partitions, **kw)
    return Objective(rr.n, lam, h, partitions, sigma_ref=s_ref, div_ref=d_ref, **kw)


LAMBDA_GRID = np.array(cfg.LAMBDA.grid)


def lambda_path(rr: RRCollection, k: int, h: str, partitions, lams=LAMBDA_GRID, refs=None,
                beta: float | None = None, measure: RRCollection | None = None, **kw):
    """Greedy solutions for increasing lambda on ONE sample (refs and incidence cache shared).
    Returns [(lam, result, spread), ...] starting with lambda = 0 (greedy IM); the spread is measured on
    `measure` (an independent check sample) when given, else on rr. With beta the sweep ends at the
    first lambda whose spread falls below (1 - beta) times that of lambda = 0."""
    m = measure or rr
    refs = refs or scale_refs(rr, k, h, partitions, **kw)
    res = celf_rr(rr, Objective(rr.n, 0.0), k)
    path = [(0.0, res, m.estimate(res["seeds"])[0])]
    res["obj"] = Objective(rr.n, 0.0, h, partitions, sigma_ref=refs[0], div_ref=refs[1], **kw)
    for lam in lams:
        obj = scale_free(rr, k, float(lam), h, partitions, refs=refs, **kw)
        res = celf_rr(rr, obj, k)
        res["obj"] = obj
        path.append((float(lam), res, m.estimate(res["seeds"])[0]))
        if beta is not None and path[-1][2] < (1 - beta) * path[0][2]:
            break
    return path


def pick_budget(path, beta: float):
    """Largest parameter such that every one before it on the path keeps >= (1 - beta) of path[0]'s spread."""
    best = path[0]
    for p in path[1:]:
        if p[2] < (1 - beta) * path[0][2]:
            break
        best = p
    return best


def budget_lambda(rr: RRCollection, k: int, h: str, partitions, beta: float, refs=None,
                  check: RRCollection | None = None, **kw):
    """Spread-budgeted diversity: the user states how much spread may be given up (beta, e.g. 5%)
    instead of a weight lambda. lambda is the largest grid value whose greedy solution, and every
    smaller one, keeps >= (1 - beta) of greedy-IM's spread. Seeds are optimised on rr; the spread used
    for the decision is measured on `check`, an independent sample, because estimates on rr are biased
    upwards for the seeds chosen on it (winner's curse) and the budget would be overshot. The guarantee
    of Theorem 2 holds for all lambda at once (Corollary 1), so a data-driven lambda keeps it."""
    t0 = time.perf_counter()
    refs = refs or scale_refs(rr, k, h, partitions, **kw)
    path = lambda_path(rr, k, h, partitions, refs=refs, beta=beta, measure=check, **kw)
    lam, res, _ = pick_budget(path, beta)
    return dict(seeds=res["seeds"], lam=lam, time=time.perf_counter() - t0, obj=res["obj"],
                evals=sum(p[1]["evals"] for p in path), trace=res["trace"])


def greedy_rr(rr: RRCollection, obj: Objective, k: int):
    """Plain greedy: recompute every marginal gain in every iteration."""
    t0 = time.perf_counter()
    L = obj.label_matrix(rr.root)
    covered = np.zeros(rr.size, bool)
    s, sigma = np.zeros(obj.K), 0.0
    seeds, trace, evals = [], [], 0
    chosen = np.zeros(rr.n, bool)
    for _ in range(k):
        g = _initial_gains(rr, obj, L, covered, s)
        g[chosen] = -np.inf
        evals += rr.n - len(seeds)
        v = int(np.argmax(g))
        ids, dsig, ds = _delta(rr, obj, L, v, covered)
        covered[ids] = True
        sigma += dsig
        s += ds
        seeds.append(v)
        chosen[v] = True
        trace.append(obj.value(sigma, s))
    return dict(seeds=seeds, time=time.perf_counter() - t0, evals=evals, trace=trace)


def imm(graph, k: int, eps: float = cfg.ALGO.imm_eps, ell: float = cfg.ALGO.imm_ell, seed: int = 0):
    """IMM (Tang, Shi, Xiao, SIGMOD 2015) for plain influence maximisation."""
    t0 = time.perf_counter()
    n = graph.n
    ell = ell * (1 + math.log(2) / math.log(n))
    logcnk = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    eps_p = math.sqrt(2) * eps
    lam_p = (2 + 2 * eps_p / 3) * (logcnk + ell * math.log(n) + math.log(math.log2(n))) * n / eps_p ** 2
    obj = Objective(n, 0.0)
    LB = 1.0
    for i in range(1, int(math.log2(n))):
        x = n / 2 ** i
        rr = RRCollection(graph, int(math.ceil(lam_p / x)), seed=seed + i)
        res = celf_rr(rr, obj, k)
        frac = rr.estimate(res["seeds"])[0] / n
        if n * frac >= (1 + eps_p) * x:
            LB = n * frac / (1 + eps_p)
            break
    alpha = math.sqrt(ell * math.log(n) + math.log(2))
    beta = math.sqrt((1 - 1 / math.e) * (logcnk + ell * math.log(n) + math.log(2)))
    lam_star = 2 * n * ((1 - 1 / math.e) * alpha + beta) ** 2 / eps ** 2
    theta = int(math.ceil(lam_star / LB))
    rr = RRCollection(graph, theta, seed=seed + 1000)
    res = celf_rr(rr, obj, k)
    res.update(time=time.perf_counter() - t0, theta=theta)
    return res


# ----------------------------------------------------------------------------- Monte Carlo
class MCEstimator:
    def __init__(self, graph, obj: Objective, R: int = cfg.ALGO.mc_greedy_runs):
        self.g, self.obj, self.R = graph, obj, R

    def value(self, seeds, rseed: int) -> float:
        if not seeds:
            return 0.0
        f = mc_activation(self.g, seeds, self.R, rseed)
        parts = [np.bincount(lab, weights=f, minlength=lab.max() + 1) for lab in self.obj.partitions]
        return self.obj.value(float(f.sum()), self.obj.concat(parts))


def greedy_mc(graph, obj: Objective, k: int, R: int = cfg.ALGO.mc_greedy_runs, seed: int = 0, n_threads: int = cfg.ALGO.mc_threads):
    t0 = time.perf_counter()
    est = MCEstimator(graph, obj, R)
    seeds, trace, evals, cur = [], [], 0, 0.0
    with ThreadPoolExecutor(n_threads) as ex:
        for it in range(k):
            cand = [v for v in range(graph.n) if v not in seeds]
            rseed = seed * 100003 + it            # common random numbers inside an iteration
            vals = list(ex.map(lambda v: est.value(seeds + [v], rseed), cand))
            evals += len(cand)
            best = int(np.argmax(vals))
            seeds.append(cand[best])
            cur = vals[best]
            trace.append(cur)
    return dict(seeds=seeds, time=time.perf_counter() - t0, evals=evals, trace=trace)


def celf_mc(graph, obj: Objective, k: int, R: int = cfg.ALGO.mc_greedy_runs, seed: int = 0, n_threads: int = cfg.ALGO.mc_threads):
    t0 = time.perf_counter()
    est = MCEstimator(graph, obj, R)
    with ThreadPoolExecutor(n_threads) as ex:
        g0 = list(ex.map(lambda v: est.value([v], seed * 100003), range(graph.n)))
    evals = graph.n
    heap = [(-g, v, 0) for v, g in enumerate(g0)]
    heapq.heapify(heap)
    seeds, trace, cur = [], [], 0.0
    base = {}                                     # F(S) per iteration, same random numbers as F(S+v)
    while len(seeds) < k:
        negg, v, it = heapq.heappop(heap)
        if it == len(seeds):
            seeds.append(v)
            cur += -negg
            trace.append(cur)
            continue
        rseed = seed * 100003 + len(seeds)
        if len(seeds) not in base:
            base[len(seeds)] = est.value(seeds, rseed)
        val = est.value(seeds + [v], rseed)
        evals += 1
        heapq.heappush(heap, (-(val - base[len(seeds)]), v, len(seeds)))
    return dict(seeds=seeds, time=time.perf_counter() - t0, evals=evals, trace=trace)


# ----------------------------------------------------------------------------- heuristics
def random_seeds(n: int, k: int, seed: int = 0):
    t0 = time.perf_counter()
    s = np.random.default_rng(seed).choice(n, k, replace=False).tolist()
    return dict(seeds=s, time=time.perf_counter() - t0, evals=0)


def degree_seeds(graph, k: int):
    t0 = time.perf_counter()
    s = np.argsort(-graph.out_degree(), kind="stable")[:k].tolist()
    return dict(seeds=s, time=time.perf_counter() - t0, evals=0)


def pagerank_seeds(graph, k: int, alpha: float = cfg.ALGO.pagerank_alpha, iters: int = cfg.ALGO.pagerank_iters):
    """PageRank on the reversed graph: a node is important if it points to important nodes."""
    t0 = time.perf_counter()
    n = graph.n
    A = sp.csr_matrix((np.ones(graph.m), (graph.src, graph.dst)), shape=(n, n))  # u -> v
    indeg = np.asarray(A.sum(axis=0)).ravel()
    P = A.multiply(1.0 / np.maximum(indeg, 1)).tocsr()          # walk v -> u on reversed edges
    r = np.full(n, 1.0 / n)
    for _ in range(iters):
        r_new = alpha * (P @ r) + (1 - alpha) / n
        r_new += alpha * r[indeg == 0].sum() / n
        if np.abs(r_new - r).sum() < 1e-10:
            break
        r = r_new
    s = np.argsort(-r, kind="stable")[:k].tolist()
    return dict(seeds=s, time=time.perf_counter() - t0, evals=0)


def maximin_saturate(rr: RRCollection, labels: np.ndarray, k: int, iters: int = cfg.ALGO.saturate_iters):
    """Maximin fairness  max_S min_j sigma_j(S)/|C_j|  (Tsang et al., IJCAI 2019), which is not
    submodular. Solved with SATURATE (Krause et al., JMLR 2008): binary search on the level c; for
    each c, greedily maximise the submodular truncation  sum_j min(x_j, c)  and test whether every
    community reaches c. A tiny spread term breaks ties once all groups are saturated."""
    t0 = time.perf_counter()
    lo, hi, best, evals = 0.0, 1.0, None, 0
    for _ in range(iters):
        c = (lo + hi) / 2
        res = celf_rr(rr, Objective(rr.n, 0.999, "sat", [labels], tau=c), k)
        evals += res["evals"]
        _, (s,) = rr.estimate(res["seeds"], [labels])
        if (s / np.bincount(labels)).min() >= c * 0.999:
            lo, best = c, res["seeds"]
        else:
            hi = c
    if best is None:                                  # no positive level reachable
        best = celf_rr(rr, Objective(rr.n, 0.0), k)["seeds"]
    return dict(seeds=best, time=time.perf_counter() - t0, evals=evals, level=lo)


def proportional_quota(labels: np.ndarray, k: int) -> np.ndarray:
    """Largest-remainder apportionment of k seeds proportional to community size."""
    sz = np.bincount(labels).astype(float)
    exact = k * sz / sz.sum()
    q = np.floor(exact).astype(np.int64)
    rem = k - q.sum()
    q[np.argsort(-(exact - q), kind="stable")[:rem]] += 1
    return q


def comm_quota(rr: RRCollection, labels: np.ndarray, k: int):
    """Greedy IM under a partition matroid: community j gets a quota ~ |C_j|."""
    res = celf_rr(rr, Objective(rr.n, 0.0), k, quota=(labels, proportional_quota(labels, k)))
    return res


def comm_round_robin(graph, labels: np.ndarray, k: int):
    """Visit communities (largest first) in turn, pick the highest out-degree node of each."""
    t0 = time.perf_counter()
    deg = graph.out_degree()
    J = labels.max() + 1
    queues = [list(np.flatnonzero(labels == j)[np.argsort(-deg[labels == j], kind="stable")]) for j in range(J)]
    seeds, j = [], 0
    while len(seeds) < min(k, graph.n):
        if queues[j % J]:
            seeds.append(int(queues[j % J].pop(0)))
        j += 1
    return dict(seeds=seeds, time=time.perf_counter() - t0, evals=0)
