"""Các số liệu bổ sung dùng trên poster -> results/poster_stats.md

Chạy từ thư mục dự án:  python experiments/poster_stats.py
Đầu vào: results/main_ic.csv, results/budget_ic.csv, results/budget_wc.csv, results/when_it_helps.csv.

1. Wilcoxon cặp theo lần lặp TẠI TỪNG k (n = 10), không gộp các k như analysis.py (các cặp cùng lần lặp
   nhưng khác k dùng chung mẫu RR nên không độc lập). Holm trong mỗi (dataset, k). Với n = 10, p hai phía
   nhỏ nhất là 2/1024 ≈ 0,002, sau Holm với 5 đối chứng là ≈ 0,0098.
2. Tách số cộng đồng được phủ thành phần có seed / chỉ nhờ lan truyền.
3. Mức spread mất lớn nhất của từng phương pháp (k ≥ 10 và mọi k).
4. Các điểm số cộng đồng giảm khi nới ngân sách β (so sánh cùng ngân sách).
5. Quy tắc ngưỡng cho "khi nào nên dùng DA-log" và tương quan trong từng mạng.
"""
import numpy as np
import pandas as pd
from scipy import stats

from pathlib import Path

from common import RESULTS as _RESULTS

RESULTS = Path(_RESULTS)

OURS = "DA-log (ours)"
BASE = [("CELF-IM", "IM thuần"), ("Welfare a=-2 (Rahm.'21)", "Welfare α=−2"), ("CC-DIM-linear", "CC-DIM (1/J)"),
        ("Maximin (Tsang'19)", "Maximin"), ("Comm-RoundRobin", "Chia đều")]
SETS = [("email-eu-core", "email-Eu-core", 42), ("ca-hepph", "ca-HepPh", 37), ("epinions", "Epinions", 28)]
KS = [10, 20, 30, 40, 50]


def holm(p):
    p = np.asarray(p, float)
    adj, run = np.empty_like(p), 0.0
    for i, j in enumerate(np.argsort(p)):
        run = max(run, (len(p) - i) * p[j])
        adj[j] = min(1.0, run)
    return adj


def star(p):
    return "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "ns"


def per_k_tests(d, out):
    out.append("## 1. Wilcoxon cặp tại từng k: # cộng đồng được phủ, IC-0.01\n")
    out.append("Ô ghi: chênh lệch trung bình (DA-log − đối chứng) và mức ý nghĩa sau Holm "
               "(** p < 0.01; * p < 0.05; ns: không có ý nghĩa). n = 10 lần lặp; mức nhỏ nhất đạt được ≈ 0.0098.\n")
    out.append("| Dataset | k | " + " | ".join(lbl for _, lbl in BASE) + " |")
    out.append("|---|---:|" + "---|" * len(BASE))
    for ds, name, _ in SETS:
        for k in KS:
            x = d[(d.dataset == ds) & (d.k == k)]
            ours = x[x.method == OURS].set_index("rep").reached_any
            diffs = [ours - x[x.method == m].set_index("rep").reached_any for m, _ in BASE]
            ps = [1.0 if (df == 0).all() else stats.wilcoxon(df).pvalue for df in diffs]
            cells = [f"{df.mean():+.1f} {star(p)}" for df, p in zip(diffs, holm(ps))]
            out.append(f"| {name} | {k} | " + " | ".join(cells) + " |")


def split(d, out, k=20):
    out.append(f"\n## 2. Phần có seed và phần chỉ nhờ lan truyền (IC-0.01, k = {k})\n")
    out.append("Phủ = # cộng đồng có ≥ 1 thành viên kích hoạt kỳ vọng (kể cả seed). "
               "Chỉ nhờ lan truyền = phủ − # cộng đồng có seed. Spread mất so với IM thuần.\n")
    out.append("| Dataset | Phương pháp | Phủ | Có seed | Chỉ nhờ lan truyền | Spread mất |")
    out.append("|---|---|---:|---:|---:|---:|")
    for ds, name, _ in SETS:
        x = d[(d.dataset == ds) & (d.k == k)]
        base = x[x.method == "CELF-IM"].set_index("rep").spread
        for m, lbl in BASE[:1] + BASE[3:] + [(OURS, "DA-log")]:
            r = x[x.method == m].set_index("rep")
            loss = 100 * (1 - r.spread / base).mean()
            out.append(f"| {name} | {lbl} | {r.reached_any.mean():.1f} | {r.seed_comms.mean():.1f} | "
                       f"{r.reached_any.mean() - r.seed_comms.mean():.1f} | {loss:.1f}% |")


def max_loss(d, out):
    out.append("\n## 3. Spread mất lớn nhất của từng phương pháp (IC-0.01, mọi dataset)\n")
    out.append("| Phương pháp | k ≥ 10 | mọi k | ở đâu (mọi k) |")
    out.append("|---|---:|---:|---|")
    for m, lbl in BASE[1:] + [(OURS, "DA-log")]:
        rows = []
        for (ds, k), x in d.groupby(["dataset", "k"]):
            base = x[x.method == "CELF-IM"].set_index("rep").spread
            r = x[x.method == m].set_index("rep")
            rows.append((100 * (1 - r.spread / base).mean(), ds, k))
        hi = max(rows)
        hi10 = max(r for r in rows if r[2] >= 10)
        out.append(f"| {lbl} | {hi10[0]:.1f}% | {hi[0]:.1f}% | {hi[1]}, k = {hi[2]} |")


def budget_drops(out):
    out.append("\n## 4. Số cộng đồng được phủ giảm khi nới β (so sánh cùng ngân sách)\n")
    out.append("Liệt kê mọi (dataset, k) mà trung bình 10 lần lặp giảm > 0.05 cộng đồng so với β nhỏ hơn.\n")
    out.append("| Xác suất lan | Họ | Dataset | k | Giảm tối đa | Theo β = 1, 2, 5, 10, 20% |")
    out.append("|---|---|---|---:|---:|---|")
    for model, tag in [("ic", "IC-0.01"), ("wc", "IC-WC")]:
        b = pd.read_csv(RESULTS / f"budget_{model}.csv")
        for fam, lbl in [(OURS, "DA-log"), ("CC-DIM-linear", "CC-DIM (1/J)")]:
            g = b[b.family == fam].groupby(["dataset", "k", "beta"]).reached_any.mean()
            for (ds, k), s in g.groupby(level=[0, 1]):
                v = s.values
                drop = max(v[:i + 1].max() - v[i] for i in range(len(v)))
                if drop > 0.05:
                    out.append(f"| {tag} | {lbl} | {ds} | {k} | {drop:.1f} | " + " · ".join(f"{x:.1f}" for x in v) + " |")


def threshold(out):
    w = pd.read_csv(RESULTS / "when_it_helps.csv")
    out.append("\n## 5. Khi nào nên dùng DA-log: quy tắc ngưỡng\n")
    out.append(f"{len(w)} điểm (dataset × k × cách gán xác suất). Độ lệch = 1 − Jain(IM thuần); "
               "lợi = số cộng đồng được phủ tăng thêm.\n")
    out.append("| Ngưỡng độ lệch | # điểm trên ngưỡng | Tỷ lệ tăng ≥ 2 (trên) | Tỷ lệ tăng ≥ 2 (dưới) | Trung vị lợi (trên) |")
    out.append("|---:|---:|---:|---:|---:|")
    for t in (0.2, 0.3, 0.4, 0.5):
        hi, lo = w[w.imbalance > t], w[w.imbalance <= t]
        out.append(f"| {t:.1f} | {len(hi)} | {(hi.d_reached_any >= 2).mean():.0%} | "
                   f"{(lo.d_reached_any >= 2).mean():.0%} | {hi.d_reached_any.median():.1f} |")
    r_all = stats.spearmanr(w.imbalance, w.d_reached_any).statistic
    r_cost = stats.spearmanr(w.imbalance, w.spread_loss).statistic
    out.append(f"\nSpearman gộp mọi điểm: lợi ρ = {r_all:+.3f}, chi phí spread ρ = {r_cost:+.3f}. "
               "Không báo p: các điểm cùng mạng không độc lập. Trong từng mạng:\n")
    for ds, g in w.groupby("dataset"):
        if g.d_reached_any.nunique() > 1:
            out.append(f"- {ds}: ρ = {stats.spearmanr(g.imbalance, g.d_reached_any).statistic:+.2f} ({len(g)} điểm)")
        else:
            out.append(f"- {ds}: lợi luôn bằng {g.d_reached_any.iloc[0]:.0f}, không tính được ρ")


def main():
    d = pd.read_csv(RESULTS / "main_ic.csv")
    out = ["# Số liệu bổ sung cho poster\n", "Sinh bởi `experiments/poster_stats.py`; không sửa tay.\n"]
    per_k_tests(d, out)
    split(d, out)
    max_loss(d, out)
    budget_drops(out)
    threshold(out)
    (RESULTS / "poster_stats.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("results/poster_stats.md")


if __name__ == "__main__":
    main()
