"""Load real-world networks, build CSR structures and community partitions.

All graphs are reduced to their largest weakly connected component, relabelled
0..n-1, self-loops removed, undirected edges replaced by two directed edges.
Diffusion is the Independent Cascade (IC) model. Edge probabilities default to the Weighted Cascade
(WC) assignment p_uv = 1 / indeg(v) (a special case of IC, Kempe et al. 2003); "ic" = uniform p_uv.
"""
from __future__ import annotations

import gzip
import os
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
from . import config as cfg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")

# name -> (file, directed, ground-truth source, citation)
DATASETS = {
    "netscience": ("netscience/netscience.gml", False, None,
                   "Newman (2006), Phys. Rev. E 74, 036104 - www-personal.umich.edu/~mejn/netdata"),
    "polblogs": ("polblogs/polblogs.gml", True, "gml_value",
                 "Adamic & Glance (2005), LinkKDD - www-personal.umich.edu/~mejn/netdata"),
    "email-eu-core": ("email-Eu-core.txt.gz", True, "email-Eu-core-department-labels.txt.gz",
                      "Leskovec et al. (2007) TKDD; Yin et al. (2017) KDD - snap.stanford.edu"),
    "ca-hepph": ("ca-HepPh.txt.gz", False, None,
                 "Leskovec et al. (2007) TKDD - snap.stanford.edu"),
    "epinions": ("soc-Epinions1.txt.gz", True, None,
                 "Richardson et al. (2003) ISWC - snap.stanford.edu"),
}


@dataclass
class Graph:
    name: str
    n: int
    src: np.ndarray            # directed edge list (after preprocessing)
    dst: np.ndarray
    out_ptr: np.ndarray = field(repr=False, default=None)
    out_idx: np.ndarray = field(repr=False, default=None)
    out_p: np.ndarray = field(repr=False, default=None)
    in_ptr: np.ndarray = field(repr=False, default=None)
    in_idx: np.ndarray = field(repr=False, default=None)
    in_p: np.ndarray = field(repr=False, default=None)
    ground_truth: np.ndarray | None = None   # community label per node, or None
    directed: bool = True
    model: str = "wc"

    @property
    def m(self) -> int:
        return int(self.src.size)

    def build(self, model: str = "wc", p_ic: float = cfg.DIFFUSION.p_ic) -> "Graph":
        # Bước 4: Xác suất cạnh
        n = self.n
        self.model = model
        indeg = np.bincount(self.dst, minlength=n)
        p = 1.0 / indeg[self.dst] if model == "wc" else np.full(self.m, p_ic)
        o = np.lexsort((self.dst, self.src))
        self.out_idx = self.dst[o].astype(np.int32)
        self.out_p = p[o]
        self.out_ptr = np.concatenate([[0], np.cumsum(np.bincount(self.src, minlength=n))]).astype(np.int64)
        i = np.lexsort((self.src, self.dst))
        self.in_idx = self.src[i].astype(np.int32)
        self.in_p = p[i]
        self.in_ptr = np.concatenate([[0], np.cumsum(indeg)]).astype(np.int64)
        return self

    def out_degree(self) -> np.ndarray:
        return np.diff(self.out_ptr)


def _read_snap(path: str) -> np.ndarray:
    with gzip.open(path, "rt") as f:
        rows = [ln.split() for ln in f if ln.strip() and not ln.startswith("#")]
    return np.array(rows, dtype=np.int64)[:, :2]


def _read_gml(path: str):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    if "multigraph" not in text:                       # polblogs contains duplicate edges
        text = text.replace("graph [", "graph [\n  multigraph 1", 1).replace("graph\n[", "graph\n[\n  multigraph 1", 1)
    g = nx.parse_gml(text, label="id")
    return g


def _preprocess(edges: np.ndarray, directed: bool, labels: dict | None):
    # Bước 2: Thành phần liên thông (bỏ self-loop)
    edges = edges[edges[:, 0] != edges[:, 1]]
    # Bước 3: Vô hướng -> có hướng
    if not directed:
        edges = np.vstack([edges, edges[:, ::-1]])
    edges = np.unique(edges, axis=0)
    g = nx.DiGraph()
    g.add_edges_from(edges.tolist())
    if labels is not None:
        g.add_nodes_from(labels.keys())
    lcc = max(nx.weakly_connected_components(g), key=len)
    old = np.array(sorted(lcc))
    remap = {v: i for i, v in enumerate(old.tolist())}
    keep = np.isin(edges[:, 0], old) & np.isin(edges[:, 1], old)
    e = edges[keep]
    src = np.array([remap[v] for v in e[:, 0].tolist()], dtype=np.int64)
    dst = np.array([remap[v] for v in e[:, 1].tolist()], dtype=np.int64)
    gt = None
    if labels is not None:
        raw = np.array([labels[v] for v in old.tolist()])
        gt = relabel_by_size(raw)
    return len(old), src, dst, gt


def relabel_by_size(labels: np.ndarray) -> np.ndarray:
    """Relabel communities 0..J-1 in decreasing size order."""
    uniq, inv, cnt = np.unique(labels, return_inverse=True, return_counts=True)
    order = np.argsort(-cnt, kind="stable")
    rank = np.empty_like(order)
    rank[order] = np.arange(order.size)
    return rank[inv].astype(np.int64)


def load(name: str, model: str = "wc", p_ic: float = cfg.DIFFUSION.p_ic) -> Graph:
    # Bước 1: Đọc dữ liệu gốc (từ data/raw)
    os.makedirs(PROC, exist_ok=True)
    cache = os.path.join(PROC, f"{name}.npz")
    fname, directed, gt_src, _ = DATASETS[name]
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=False)
        gt = z["gt"] if z["gt"].size else None
        return Graph(name, int(z["n"]), z["src"], z["dst"], ground_truth=gt, directed=directed).build(model, p_ic)

    path = os.path.join(RAW, fname)
    labels = None
    if fname.endswith(".gml"):
        g = _read_gml(path)
        edges = np.array([(u, v) for u, v in g.edges()], dtype=np.int64)
        if gt_src == "gml_value":
            labels = {v: int(d["value"]) for v, d in g.nodes(data=True)}
    else:
        edges = _read_snap(path)
        if gt_src is not None:
            lab = _read_snap(os.path.join(RAW, gt_src))
            labels = {int(a): int(b) for a, b in lab}
    n, src, dst, gt = _preprocess(edges, directed, labels)
    np.savez(cache, n=n, src=src, dst=dst, gt=gt if gt is not None else np.array([]))
    return Graph(name, n, src, dst, ground_truth=gt, directed=directed).build(model, p_ic)


def louvain(graph: Graph, resolution: float = 1.0, seed: int = 0) -> np.ndarray:
    # Bước 5: Cộng đồng (Louvain)
    import community as community_louvain  # python-louvain

    cache = os.path.join(PROC, f"{graph.name}_louvain_r{resolution}_s{seed}.npy")
    if os.path.exists(cache):
        return np.load(cache)
    g = nx.Graph()
    g.add_nodes_from(range(graph.n))
    g.add_edges_from(zip(graph.src.tolist(), graph.dst.tolist()))
    part = community_louvain.best_partition(g, resolution=resolution, random_state=seed)
    lab = relabel_by_size(np.array([part[v] for v in range(graph.n)]))
    np.save(cache, lab)
    return lab


def merge_small(graph: Graph, labels: np.ndarray, min_size: int) -> np.ndarray:
    # Bước 6: Gộp nhóm nhỏ
    import scipy.sparse as sp

    sz = np.bincount(labels)
    big = np.flatnonzero(sz >= min_size)
    if big.size == sz.size:
        return labels
    remap = np.full(sz.size, -1)
    remap[big] = np.arange(big.size)
    lab = remap[labels]
    A = sp.csr_matrix((np.ones(graph.m), (graph.src, graph.dst)), shape=(graph.n, graph.n))
    A = (A + A.T).tocsr()
    while (lab < 0).any():
        assigned = np.flatnonzero(lab >= 0)
        onehot = sp.csr_matrix((np.ones(assigned.size), (assigned, lab[assigned])), shape=(graph.n, big.size))
        counts = A @ onehot
        todo = np.flatnonzero(lab < 0)
        sub = counts[todo]
        has = np.asarray(sub.sum(axis=1)).ravel() > 0
        lab[todo[has]] = np.asarray(sub[has].argmax(axis=1)).ravel()
    return relabel_by_size(lab)


def communities(graph: Graph, source: str = "auto", resolution: float = 1.0, seed: int = 0,
                min_frac: float = 0.0) -> np.ndarray:
    # Bước 5 & 6: Cộng đồng & gộp nhóm nhỏ
    if source == "truth" or (source == "auto" and graph.ground_truth is not None):
        if graph.ground_truth is None:
            raise ValueError(f"{graph.name} has no ground-truth communities")
        return graph.ground_truth
    lab = louvain(graph, resolution, seed)
    return merge_small(graph, lab, int(min_frac * graph.n)) if min_frac > 0 else lab


def _scan_gml_block(path: str, kind: str) -> dict[str, str]:
    """Read key-value pairs from the first `node [...]` or `edge [...]` block of a GML file."""
    out: dict[str, str] = {}
    if not os.path.isfile(path):
        return out
    in_block, depth = False, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not in_block:
                if s == kind or s.startswith(f"{kind} [") or s.startswith(f"{kind}\t"):
                    in_block = True
                    if "[" in s:
                        depth = 1
                continue
            if s == "[":
                depth += 1
                continue
            if s == "]":
                depth -= 1
                if depth <= 0:
                    break
                continue
            if depth == 1 and " " in s:
                k, v = s.split(None, 1)
                out.setdefault(k, v.strip())
    return out


def _scan_snap_head(path: str) -> tuple[list[str], list[str]]:
    """Return (header_cols, first_row_values) from a gzipped SNAP edge/label file."""
    if not os.path.isfile(path):
        return [], []
    cols: list[str] = []
    first: list[str] = []
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for ln in f:
            s = ln.strip()
            if not s:
                continue
            if s.startswith("#"):
                toks = s.lstrip("#").strip().split()
                if len(toks) == 2 and all(t.isidentifier() for t in toks):
                    cols = toks
                continue
            first = s.split()
            break
    return cols, first


_ATTR_META = {
    ("node", "id"): ("Định danh duy nhất của nút trong file gốc (đánh số lại 0…n−1 sau tiền xử lý).", True),
    ("node", "label"): ("Nhãn văn bản của nút trong file gốc (tên tác giả hoặc URL blog).", False),
    ("node", "value"): ("Nhãn phân nhóm gốc của nút (dùng làm nhãn cộng đồng thật ground_truth).", True),
    ("node", "source"): ("Nguồn thư mục thu thập nút trong dữ liệu gốc.", False),
    ("edge", "source"): ("Nút nguồn của cạnh trong đồ thị gốc.", True),
    ("edge", "target"): ("Nút đích của cạnh trong đồ thị gốc.", True),
    ("edge", "value"): ("Trọng số cạnh trong file GML gốc (bỏ qua khi gán xác suất WC/IC).", False),
}


_UNITS = {
    "netscience": ("tác giả", "nhóm nghiên cứu"),
    "email-eu-core": ("nhân viên", "phòng ban"),
    "polblogs": ("blog", "phe chính trị"),
    "ca-hepph": ("tác giả", "cộng đồng"),
    "epinions": ("người dùng", "cộng đồng"),
}


def raw_schema(name: str) -> dict:
    """Inspect the actual raw file(s) of a dataset and return its raw & derived attributes."""
    fname, directed, gt_src, _ = DATASETS[name]
    path = os.path.join(RAW, fname)
    files = [fname]
    attrs: list[dict] = []

    if fname.endswith(".gml"):
        fmt = "GML"
        node_kv = _scan_gml_block(path, "node")
        edge_kv = _scan_gml_block(path, "edge")
        for k, sample in node_kv.items():
            desc, used = _ATTR_META.get(("node", k), ("Thuộc tính nút trong file GML.", False))
            if k == "value" and gt_src != "gml_value":
                used = False
            attrs.append(dict(name=k, scope="Nút", sample=sample, used=used, desc=desc))
        for k, sample in edge_kv.items():
            desc, used = _ATTR_META.get(("edge", k), ("Thuộc tính cạnh trong file GML.", False))
            if k in ("source", "target") and not directed:
                desc = f"{desc[:-1]} (vô hướng — nhân đôi thành 2 cạnh có hướng)."
            attrs.append(dict(name=k, scope="Cạnh", sample=sample, used=used, desc=desc))
    else:
        fmt = "Edge list (.txt.gz)"
        cols, first = _scan_snap_head(path)
        c0 = cols[0] if len(cols) >= 2 else "u"
        c1 = cols[1] if len(cols) >= 2 else "v"
        s0 = first[0] if len(first) >= 2 else "—"
        s1 = first[1] if len(first) >= 2 else "—"
        dir_note = "có hướng" if directed else "vô hướng — nhân đôi thành 2 cạnh có hướng"
        attrs.append(dict(name=c0, scope="Cạnh", sample=s0, used=True, desc=f"Mã nút nguồn của cạnh ({dir_note})."))
        attrs.append(dict(name=c1, scope="Cạnh", sample=s1, used=True, desc=f"Mã nút đích của cạnh ({dir_note})."))
        if gt_src is not None:
            files.append(gt_src)
            gcols, gfirst = _scan_snap_head(os.path.join(RAW, gt_src))
            gc0 = gcols[0] if len(gcols) >= 2 else "node_id"
            gc1 = gcols[1] if len(gcols) >= 2 else "department_id"
            gs0 = gfirst[0] if len(gfirst) >= 2 else "—"
            gs1 = gfirst[1] if len(gfirst) >= 2 else "—"
            attrs.append(dict(name=f"{gc0} → {gc1}", scope="Nhãn CĐ", sample=f"{gs0} → {gs1}", used=True,
                              desc="Ánh xạ nút tới cộng đồng thật (ground_truth) đọc từ tệp nhãn đi kèm."))

    # Derived attributes added during preprocessing / Graph.build()
    attrs.append(dict(
        name="p(u → v)", scope="Sau xử lý",
        sample=f"1/indeg(v) (IC-WC) · {cfg.DIFFUSION.p_ic} (IC-0.01)", used=True,
        desc="Xác suất lan truyền trên cạnh sinh bởi Graph.build() cho hai cách gán xác suất của mô hình IC: IC-WC và IC-0.01.",
    ))
    min_frac = cfg.DATASET_BY_KEY[name]["min_frac"]
    comm_sample = "nhãn thật" if gt_src else (f"Louvain γ=1, gộp <{min_frac * 100:g}%" if min_frac > 0 else "Louvain γ=1")
    attrs.append(dict(
        name="comm[v]", scope="Sau xử lý", sample=comm_sample, used=True,
        desc="Nhãn cộng đồng 0…J−1 của từng nút (đánh số lại theo kích thước cộng đồng giảm dần).",
    ))
    node_unit, comm_unit = _UNITS.get(name, ("nút", "cộng đồng"))
    return dict(format=fmt, files=files, attrs=attrs, node_unit=node_unit, comm_unit=comm_unit)
