"""Toy example: why plain IM (and CC-DIM with equal coefficients) ignores small communities.

Community A: three stars (10 leaves each) with linked hubs -> very influential.
Communities B, C: small stars attached to A through a single leaf.
Budget k = 3, IC model with WC probabilities (IC-WC). Output: results/figures/toy_example.png, results/toy.csv
"""
import networkx as nx
import numpy as np
import pandas as pd
import plotstyle as ps
from plotstyle import plt

from common import FIGURES, RESULTS, cfg

from src.algorithms import celf_rr
from src.graphs import Graph
from src.objective import Objective
from src.ris import RRCollection
from src.sampling import mc_activation

COMM_NAMES = ["A (31 nút)", "B (6 nút)", "C (6 nút)"]
COMM_COLORS = ps.SLOTS[:3]


def build(leaves=10, small_leaves=5):
    G, lab, nid, hubs, leafs = nx.Graph(), [], 0, [], []
    for _ in range(3):
        hub = nid
        hubs.append(hub)
        lab.append(0)
        nid += 1
        L = []
        for _ in range(leaves):
            G.add_edge(hub, nid)
            lab.append(0)
            L.append(nid)
            nid += 1
        leafs.append(L)
    G.add_edges_from([(hubs[0], hubs[1]), (hubs[1], hubs[2])])
    for c in (1, 2):
        hub = nid
        lab.append(c)
        nid += 1
        for _ in range(small_leaves):
            G.add_edge(hub, nid)
            lab.append(c)
            nid += 1
        G.add_edge(hub, leafs[c][0])
    return G, np.array(lab)


def blend(hex_color, a):
    c = np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return tuple((1 - a) * np.ones(3) + a * c)


def main():
    G, lab = build()
    e = np.array(G.edges())
    e = np.vstack([e, e[:, ::-1]])
    g = Graph("toy", G.number_of_nodes(), e[:, 0], e[:, 1]).build()
    rr = RRCollection(g, 400_000, strata=lab, seed=0)
    sizes = np.bincount(lab)
    methods = {
        "IM thuần (= CC-DIM, $a_j$=1)": Objective(g.n, 0.0),
        "CC-DIM tuyến tính, $a_j$=1": Objective(g.n, 0.5, "linear", [lab], coef="size"),
        "DA-log (đề xuất), λ=0.5": Objective(g.n, 0.5, "log", [lab]),
    }
    rows, sols = [], {}
    for name, obj in methods.items():
        res = celf_rr(rr, obj, 3)
        act = mc_activation(g, res["seeds"], cfg.EXPERIMENT.toy_mc_runs, 7, n_threads=8)
        cov = np.bincount(lab, weights=act) / sizes
        sols[name] = (res["seeds"], act, cov)
        rows.append(dict(method=name, seeds=res["seeds"], seed_comm=lab[res["seeds"]].tolist(),
                         spread=act.sum(), cov_A=cov[0], cov_B=cov[1], cov_C=cov[2]))
    pd.DataFrame(rows).to_csv(f"{RESULTS}/toy.csv", index=False)
    print(pd.DataFrame(rows).round(3).to_string())

    pos = nx.kamada_kawai_layout(G)
    show = ["IM thuần (= CC-DIM, $a_j$=1)", "DA-log (đề xuất), λ=0.5"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), gridspec_kw=dict(width_ratios=[1, 1, 0.8]))
    for ax, name in zip(axes[:2], show):
        seeds, act, cov = sols[name]
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color="#c3c2b7", width=0.8)
        colors = [blend(COMM_COLORS[lab[v]], 0.15 + 0.85 * act[v]) for v in G.nodes()]
        edgec = [ps.INK if v in seeds else COMM_COLORS[lab[v]] for v in G.nodes()]
        nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colors, edgecolors=edgec,
                               linewidths=[2.5 if v in seeds else 0.8 for v in G.nodes()],
                               node_size=[170 if v in seeds else 55 for v in G.nodes()])
        nx.draw_networkx_labels(G, pos, {v: "S" for v in seeds}, ax=ax, font_size=7, font_weight="bold")
        ax.set_title(f"{name}\nspread = {act.sum():.1f} nút", color=ps.INK)
        ax.axis("off")
    ax = axes[2]
    w = 0.38
    x = np.arange(3)
    for i, name in enumerate(show):
        cov = sols[name][2]
        col = ps.METHOD_COLOR["CELF-IM"] if i == 0 else ps.METHOD_COLOR["DA-log (ours)"]
        bars = ax.bar(x + (i - 0.5) * w, cov, w * 0.92, color=col, label=name.split(",")[0].split(" (")[0])
        ax.bar_label(bars, labels=[f"{c:.0%}" for c in cov], fontsize=7, color=ps.INK2, padding=2)
    ax.set_xticks(x, COMM_NAMES)
    ax.set_ylabel("Độ phủ cộng đồng (tỉ lệ nút được kích hoạt)")
    ax.set_ylim(0, 1.15)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    ax.set_title("Độ phủ từng cộng đồng, k = 3", color=ps.INK)
    for c, txt in enumerate(COMM_NAMES):
        axes[0].plot([], [], "o", color=COMM_COLORS[c], label=txt)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, bbox_to_anchor=(0.36, -0.04),
               title="Cộng đồng (màu càng đậm = xác suất được kích hoạt càng cao; viền đen chữ S = seed)",
               title_fontsize=8)
    fig.savefig(f"{FIGURES}/toy_example.png")
    print("saved")


if __name__ == "__main__":
    main()
