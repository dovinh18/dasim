"""Brute-force check: the LP-dual bound of certify.py must upper-bound the exact optimum of the sample problem."""
import itertools, time
import numpy as np
from common import setup
from src.algorithms import celf_rr, scale_free
from src import certify

g, lab, rr = setup("netscience", seed=0, theta=20000)
for h, lam in [("log", 0.5), ("log", 0.9), ("linear", 0.5), ("sat", 0.5)]:
    for k in [2, 3]:
        obj = scale_free(rr, k, lam, h, [lab])
        G = certify._Concave(obj, lab); J = G.size.size
        comm = lab[rr.root]; th = np.bincount(comm, minlength=J).astype(float)
        # exact sample objective for every k-set, vectorised over candidates for the last element
        def F(seeds):
            cov = rr.covered(seeds)
            return float(G.g(np.bincount(comm[cov], minlength=J) / th).sum())
        res = celf_rr(rr, obj, k); seeds = res["seeds"]
        fg = F(seeds)
        # restrict brute force to the 60 nodes with largest singleton value (+ greedy seeds) for k = 3
        single = np.array([F([v]) for v in range(g.n)])
        cand = range(g.n) if k == 2 else sorted(set(np.argsort(-single)[:60]) | set(seeds))
        t = time.time(); best = max(F(list(c)) for c in itertools.combinations(cand, k))
        cov = rr.covered(seeds); a1 = np.bincount(comm[cov], minlength=J) / th
        lp = certify._lp_dual(rr, comm, th, G, a1, ~cov, k, 300, obj.K > 0)[0]
        on = certify.online_bound(rr, obj, seeds, k)
        ok = lp >= best - 1e-9 and on >= best - 1e-9
        print(f"h={h} lam={lam} k={k}: greedy {fg:.4f}  brute-force OPT {best:.4f}{' (top-60)' if k == 3 else ''}  "
              f"LP bound {lp:.4f}  online {on:.4f}  valid={ok}  ({time.time()-t:.0f}s)", flush=True)
