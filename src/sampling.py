"""Numba kernels for the Independent Cascade model.

- reverse reachable (RR) set generation (Borgs et al. 2014) from given roots;
- forward Monte Carlo simulation returning per-node activation frequencies.
Numba's RNG state is thread-local, so chunks can run in parallel threads.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np
from numba import njit
from . import config as cfg

N_THREADS = cfg.SAMPLING.threads   # parallelism only; results do not depend on it


@njit(nogil=True, cache=True)
def _rr_kernel(in_ptr, in_idx, in_p, roots, seed):
    np.random.seed(seed)
    n = in_ptr.size - 1
    mark = np.full(n, -1, np.int64)
    cap = roots.size * 16 + 1024
    out = np.empty(cap, np.int32)
    ptr = np.empty(roots.size + 1, np.int64)
    ptr[0] = 0
    pos = 0
    for i in range(roots.size):
        r = roots[i]
        mark[r] = i
        if pos >= cap:
            cap *= 2
            tmp = np.empty(cap, np.int32)
            tmp[:pos] = out[:pos]
            out = tmp
        out[pos] = r
        head = pos
        pos += 1
        while head < pos:
            u = out[head]
            head += 1
            for e in range(in_ptr[u], in_ptr[u + 1]):
                w = in_idx[e]
                if mark[w] != i and np.random.random() < in_p[e]:
                    mark[w] = i
                    if pos >= cap:
                        cap *= 2
                        tmp = np.empty(cap, np.int32)
                        tmp[:pos] = out[:pos]
                        out = tmp
                    out[pos] = w
                    pos += 1
        ptr[i + 1] = pos
    return ptr, out[:pos].copy()


CHUNK = cfg.SAMPLING.chunk   # roots per RNG stream; fixed, so the sample does not depend on the number of threads


def rr_sets(graph, roots: np.ndarray, seed: int, n_threads: int = N_THREADS):
    """Generate one RR set per root. Returns (ptr, nodes) in CSR layout.
    Roots are cut into fixed-size chunks, each with its own seed; threads only decide how many chunks
    run at once, so the result is identical for any n_threads."""
    roots = np.ascontiguousarray(roots, dtype=np.int64)
    chunks = [roots[i:i + CHUNK] for i in range(0, max(roots.size, 1), CHUNK)]
    args = (graph.in_ptr, graph.in_idx, graph.in_p)
    with ThreadPoolExecutor(max(1, min(n_threads, len(chunks)))) as ex:
        parts = list(ex.map(lambda ic: _rr_kernel(*args, ic[1], seed * 100_003 + ic[0]), enumerate(chunks)))
    ptrs, nodes, off = [np.zeros(1, np.int64)], [], 0
    for p, nd in parts:
        ptrs.append(p[1:] + off)
        nodes.append(nd)
        off += nd.size
    return np.concatenate(ptrs), np.concatenate(nodes)


@njit(nogil=True, cache=True)
def _mc_kernel(out_ptr, out_idx, out_p, seeds, R, seed):
    np.random.seed(seed)
    n = out_ptr.size - 1
    freq = np.zeros(n, np.float64)
    mark = np.full(n, -1, np.int64)
    queue = np.empty(n, np.int32)
    for r in range(R):
        pos = 0
        for s in seeds:
            if mark[s] != r:
                mark[s] = r
                queue[pos] = s
                pos += 1
        head = 0
        while head < pos:
            u = queue[head]
            head += 1
            for e in range(out_ptr[u], out_ptr[u + 1]):
                w = out_idx[e]
                if mark[w] != r and np.random.random() < out_p[e]:
                    mark[w] = r
                    queue[pos] = w
                    pos += 1
        for j in range(pos):
            freq[queue[j]] += 1.0
    return freq


def mc_activation(graph, seeds, R: int, seed: int, n_threads: int = 1) -> np.ndarray:
    """Per-node activation probability estimated with R forward IC simulations."""
    seeds = np.asarray(list(seeds), dtype=np.int64)
    args = (graph.out_ptr, graph.out_idx, graph.out_p, seeds)
    if n_threads <= 1:
        return _mc_kernel(*args, R, seed) / R
    reps = [len(c) for c in np.array_split(np.arange(R), n_threads)]
    with ThreadPoolExecutor(n_threads) as ex:
        parts = list(ex.map(lambda ir: _mc_kernel(*args, ir[1], seed * 7919 + ir[0]), enumerate(reps)))
    return np.sum(parts, axis=0) / R
