"""Community-stratified Reverse Influence Sampling.

Roots are drawn uniformly *within* each stratum C_s (theta_s RR sets), and every
RR set carries the weight |C_s| / theta_s (inverse inclusion probability).
For any seed set S and any node subset C (not only the strata):

    sigma_C(S) = E[ #activated nodes in C ] ~= sum_{i : RR_i hit by S, root_i in C} weight_i

which is unbiased because, inside each stratum, roots are uniform. The same
sample therefore estimates the total spread, the spread inside every community
of every partition, and the objective for every lambda -> it can be reused.
"""
from __future__ import annotations

import time

import numpy as np

from . import config as cfg
from .sampling import rr_sets


class RRCollection:
    def __init__(self, graph, theta: int, strata: np.ndarray | None = None,
                 min_per_stratum: int = cfg.SAMPLING.min_per_stratum, seed: int = 0):
        t0 = time.perf_counter()
        n = graph.n
        rng = np.random.default_rng(seed)
        if strata is None:
            strata = np.zeros(n, np.int64)
        sizes = np.bincount(strata)
        roots, weights = [], []
        for s, size in enumerate(sizes):
            if size == 0:
                continue
            th = max(min_per_stratum, int(round(theta * size / n)))
            members = np.flatnonzero(strata == s)
            roots.append(rng.choice(members, th, replace=True))
            weights.append(np.full(th, size / th))
        roots = np.concatenate(roots)
        perm = rng.permutation(roots.size)          # mix strata across threads
        self.root = roots[perm]
        self.weight = np.concatenate(weights)[perm]
        self.ptr, self.nodes = rr_sets(graph, self.root, seed)
        self.n = n
        self._build_index()
        self.gen_time = time.perf_counter() - t0

    def _build_index(self):
        lengths = np.diff(self.ptr)
        self.rr_of_entry = np.repeat(np.arange(self.size, dtype=np.int64), lengths)
        order = np.argsort(self.nodes, kind="stable")
        self.node_rr = self.rr_of_entry[order]
        self.node_ptr = np.concatenate([[0], np.cumsum(np.bincount(self.nodes, minlength=self.n))])

    @property
    def size(self) -> int:
        return int(self.root.size)

    @property
    def avg_rr_size(self) -> float:
        return float(self.nodes.size / self.size)

    def rr_of(self, v: int) -> np.ndarray:
        return self.node_rr[self.node_ptr[v]:self.node_ptr[v + 1]]

    def covered(self, seeds) -> np.ndarray:
        cov = np.zeros(self.size, bool)
        for v in seeds:
            cov[self.rr_of(v)] = True
        return cov

    def estimate(self, seeds, partitions: list[np.ndarray] = ()):
        """Return (sigma, [sigma_j per community for each partition])."""
        cov = self.covered(seeds)
        w = self.weight[cov]
        roots = self.root[cov]
        parts = [np.bincount(lab[roots], weights=w, minlength=lab.max() + 1) for lab in partitions]
        return float(w.sum()), parts
