"""Data for the Visualize pages: layouts, activation probabilities, CELF traces, cascades, RR-sets."""
from __future__ import annotations

import heapq
import time

import numpy as np

from src.algorithms import _delta, _initial_gains
from src.objective import Objective
from src.ris import RRCollection
from src.sampling import mc_activation

from src import config as cfg

from . import core

MAX_NODES = cfg.VIZ.max_nodes
MAX_EDGES = cfg.VIZ.max_edges


def _layout(sub: np.ndarray, g, lab, edges: np.ndarray):
    """Positions are computed in the browser (community pods, see GraphCanvas); placeholders keep the payload shape."""
    return np.zeros((len(sub), 2))


def _induced(g, sub: np.ndarray):
    """Undirected, de-duplicated edges of g restricted to `sub`, as index pairs into `sub`."""
    idx = np.full(g.n, -1, np.int64)
    idx[sub] = np.arange(len(sub))
    a, b = idx[g.src], idx[g.dst]
    m = (a >= 0) & (b >= 0) & (a != b)
    a, b = a[m], b[m]
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    e = np.unique(lo * len(sub) + hi)
    edges = np.stack([e // len(sub), e % len(sub)], 1)
    if len(edges) > MAX_EDGES:
        edges = edges[np.random.default_rng(0).choice(len(edges), MAX_EDGES, replace=False)]
    return edges


def sample_nodes(g, lab, include=()):
    """All nodes of small graphs; otherwise a community-stratified sample of the highest-degree nodes."""
    if g.n <= MAX_NODES:
        return np.arange(g.n)
    deg = np.bincount(g.src, minlength=g.n) + np.bincount(g.dst, minlength=g.n)
    J = int(lab.max()) + 1
    sz = np.bincount(lab, minlength=J)
    picked = [np.asarray(include, np.int64)]
    for j in range(J):
        q = max(10, int(round(MAX_NODES * sz[j] / g.n)))
        members = np.flatnonzero(lab == j)
        picked.append(members[np.argsort(-deg[members], kind="stable")[:q]])
    return np.unique(np.concatenate(picked))


def graph_payload(name: str, model: str, include=()):
    g = core.get_graph(name, model)
    lab = core.get_labels(name, model)
    include = tuple(sorted(set(int(v) for v in include)))

    def build():
        sub = sample_nodes(g, lab, include)
        edges = _induced(g, sub)
        xy = _layout(sub, g, lab, edges)
        return sub, edges, xy
    sub, edges, xy = core._memo(("layout", name, model, include if g.n > MAX_NODES else ()), build, keep=6)
    deg = np.bincount(g.src, minlength=g.n)
    return dict(
        name=name, n=g.n, m=g.m, sampled=bool(len(sub) < g.n), shown=int(len(sub)),
        J=int(lab.max()) + 1, sizes=np.bincount(lab).tolist(),
        ids=sub.tolist(), comm=lab[sub].tolist(), deg=deg[sub].tolist(),
        x=np.round(xy[:, 0], 4).tolist(), y=np.round(xy[:, 1], 4).tolist(),
        edges=edges.reshape(-1).tolist(),
    )


def activation(name: str, model: str, seeds, R: int | None = None, seed: int = 7):
    """Per-node activation probability (forward Monte Carlo) and the expected coverage of each community."""
    g = core.get_graph(name, model)
    lab = core.get_labels(name, model)
    f = mc_activation(g, seeds, R or cfg.VIZ.mc_runs_activation, seed, n_threads=cfg.VIZ.threads)
    sizes = np.bincount(lab)
    cov = np.bincount(lab, weights=f, minlength=len(sizes)) / np.maximum(sizes, 1)
    return f, cov, float(f.sum())


def celf_trace(rr: RRCollection, obj: Objective, k: int):
    """CELF as in algorithms.celf_rr but recording every step (the selection is identical)."""
    t0 = time.perf_counter()
    L = obj.label_matrix(rr.root)
    covered = np.zeros(rr.size, bool)
    s, sigma = np.zeros(obj.K), 0.0
    g0 = _initial_gains(rr, obj, L)
    heap = [(-g0[v], int(v), 0) for v in range(rr.n)]
    heapq.heapify(heap)
    steps, seeds = [], []
    evals_total = rr.n
    step_evals = 0
    while heap and len(seeds) < k:
        if step_evals == 0:
            top = [dict(node=v, bound=-ng, fresh=it == len(seeds)) for ng, v, it in heapq.nsmallest(6, heap)]
        negg, v, it = heapq.heappop(heap)
        if it == len(seeds):
            ids, dsig, ds = _delta(rr, obj, L, v, covered)
            covered[ids] = True
            sigma += dsig
            s += ds
            seeds.append(v)
            steps.append(dict(step=len(seeds), node=v, gain=-negg, sigma=sigma, F=obj.value(sigma, s),
                              cov=(s / obj.sizes).tolist(), reevals=step_evals,
                              greedy_evals=rr.n - len(seeds) + 1, top=top))
            step_evals = 0
            continue
        _, dsig, ds = _delta(rr, obj, L, v, covered)
        evals_total += 1
        step_evals += 1
        heapq.heappush(heap, (-obj.gain(s, dsig, ds), v, len(seeds)))
    return dict(seeds=seeds, steps=steps, evals=evals_total, time=time.perf_counter() - t0,
                greedy_evals=sum(rr.n - i for i in range(len(seeds))))


def cascade(name: str, model: str, seeds, seed: int = 0):
    """One live-edge realisation of the diffusion: list of nodes activated at each step."""
    g = core.get_graph(name, model)
    lab = core.get_labels(name, model)
    rng = np.random.default_rng(seed)
    active = np.zeros(g.n, bool)
    frontier = np.unique(np.asarray(list(seeds), np.int64))
    active[frontier] = True
    steps = [frontier.tolist()]
    while len(frontier) and len(steps) < cfg.VIZ.cascade_max_steps:
        new = []
        for u in frontier:
            a, b = g.out_ptr[u], g.out_ptr[u + 1]
            nb, p = g.out_idx[a:b], g.out_p[a:b]
            hit = nb[(rng.random(b - a) < p) & ~active[nb]]
            if len(hit):
                active[hit] = True
                new.append(hit)
        frontier = np.unique(np.concatenate(new)) if new else np.empty(0, np.int64)
        if len(frontier):
            steps.append(frontier.tolist())
    seen, comms = set(), []
    for st in steps:
        seen.update(lab[np.asarray(st, np.int64)].tolist())
        comms.append(len(seen))
    return dict(steps=steps, total=int(active.sum()), comms=comms, J=int(lab.max()) + 1)


def rr_sample(name: str, model: str, seeds, m: int, theta: int, seed: int = 3):
    """A small stratified RIS sample and a few of its RR-sets, plus the induced mini-graph they live in."""
    g = core.get_graph(name, model)
    lab = core.get_labels(name, model)
    rr = RRCollection(g, theta, strata=lab, min_per_stratum=5, seed=seed)
    sizes = np.diff(rr.ptr)
    rng = np.random.default_rng(seed)
    seedset = set(int(s) for s in seeds)
    ok = np.flatnonzero((sizes >= 4) & (sizes <= 45))
    ok = ok[rng.permutation(len(ok))]
    chosen, used = [], set()
    for i in ok:                                         # prefer distinct communities
        c = int(lab[rr.root[i]])
        if c in used and len(chosen) < m // 2:
            continue
        used.add(c)
        chosen.append(int(i))
        if len(chosen) == m:
            break
    sets = []
    for i in chosen:
        nodes = rr.nodes[rr.ptr[i]:rr.ptr[i + 1]].tolist()
        sets.append(dict(root=int(rr.root[i]), comm=int(lab[rr.root[i]]), weight=float(rr.weight[i]),
                         nodes=nodes, covered=bool(seedset & set(nodes))))
    union = np.unique(np.concatenate([np.asarray(s["nodes"]) for s in sets])) if sets else np.empty(0, np.int64)
    edges = _induced(g, union)
    xy = _layout(union, g, lab, edges) if len(union) else np.zeros((0, 2))
    sigma_s, (cj,) = rr.estimate(list(seedset), [lab])
    f = mc_activation(g, list(seedset), cfg.VIZ.mc_runs_rr, seed, n_threads=cfg.VIZ.threads)
    cj_mc = np.bincount(lab, weights=f, minlength=len(cj))
    return dict(theta=int(rr.size), avg_size=float(rr.avg_rr_size), sets=sets,
                ids=union.tolist(), comm=lab[union].tolist(), x=np.round(xy[:, 0], 4).tolist(),
                y=np.round(xy[:, 1], 4).tolist(), edges=edges.reshape(-1).tolist(),
                sigma_ris=float(sigma_s), sigma_mc=float(f.sum()),
                sigma_j_ris=cj.tolist(), sigma_j_mc=cj_mc.tolist(), sizes=np.bincount(lab).tolist(),
                n=g.n, J=int(lab.max()) + 1)
