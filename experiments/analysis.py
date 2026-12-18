"""Statistics on results/main_<model>.csv -> results/stats.md

1. mean and 95% confidence interval (t distribution over the REPEATS independent RR samples);
2. paired Wilcoxon signed-rank tests: DA-log vs every baseline, pairs = (k, repeat) with k >= 10,
   Holm-Bonferroni correction inside each (model, dataset, metric) family;
3. "when does diversity help": Spearman correlation between the imbalance of plain IM
   (1 - Jain index of CELF-IM) and the gain of DA-log.
"""
import os

import numpy as np
import pandas as pd
from scipy import stats

from common import RESULTS

# "ic"/"wc" are two edge-probability settings of the same IC model, not two models.
TAG = {"ic": "IC-0.01", "wc": "IC-WC"}

OURS = "DA-log (ours)"
BASELINES = ["CELF-IM", "IMM", "CC-DIM-linear", "Welfare a=0.5 (Rahm.'21)", "Welfare a=-2 (Rahm.'21)",
             "Maximin (Tsang'19)", "Comm-Quota", "Comm-RoundRobin", "Degree", "PageRank"]
METRICS = [("spread", "Spread"), ("reached_spread", "# CĐ lan truyền tới"), ("reached_any", "# CĐ ≥1 nút (kể cả seed)"),
           ("reached", "# CĐ ≥5%"),
           ("p10_cov", "Độ phủ p10"), ("min_cov", "Độ phủ min"), ("jain", "Jain"),
           ("overlap", "Trùng lặp"), ("seed_comms", "# CĐ có seed")]
DS_ORDER = ["netscience", "email-eu-core", "polblogs", "ca-hepph", "epinions"]
TABLE_METHODS = ["Random", "Degree", "PageRank", "IMM", "CELF-IM", "Comm-RoundRobin", "Comm-Quota",
                 "Maximin (Tsang'19)", "Welfare a=0.5 (Rahm.'21)", "Welfare a=-2 (Rahm.'21)", "CC-DIM-linear",
                 "DA-sat (ours)", "DA-log (ours)", "DA-log b=10% (ours)"]


def ci95(x):
    x = np.asarray(x, float)
    if x.size < 2 or np.allclose(x, x[0]):
        return 0.0
    return float(stats.t.ppf(0.975, x.size - 1) * x.std(ddof=1) / np.sqrt(x.size))


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (p.size - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def fmt(v, metric):
    if metric == "spread":
        return f"{v:,.1f}"
    if metric.startswith("reached") or metric == "seed_comms":
        return f"{v:.1f}"
    return f"{v:.3f}"


def summary_tables(d, model, out):
    for k in [20, 50]:
        out.append(f"\n### {TAG[model]}, k = {k} (trung bình ± nửa khoảng tin cậy 95%, {d.rep.nunique()} lần lặp)\n")
        for ds in DS_ORDER:
            s = d[(d.dataset == ds) & (d.k == k)]
            if s.empty:
                continue
            out.append(f"\n**{ds}**\n\n| Phương pháp | " + " | ".join(lbl for _, lbl in METRICS) +
                       " | λ̂ | Thời gian (s) |\n|---|" + "---:|" * (len(METRICS) + 2))
            for meth in TABLE_METHODS:
                r = s[s.method == meth]
                if r.empty:
                    continue
                cells = [f"{fmt(r[m].mean(), m)} ± {fmt(ci95(r[m]), m)}" for m, _ in METRICS]
                name = f"**{meth}**" if meth == OURS else meth
                lam = f"{r.lam.mean():.2f}" if "lam" in r and r.lam.notna().any() else "—"
                out.append(f"| {name} | " + " | ".join(cells) + f" | {lam} | {r.time_total.mean():.2f} |")


def wilcoxon_tables(d, model, out):
    out.append(f"\n### {TAG[model]}: kiểm định Wilcoxon cặp, DA-log so với từng baseline "
               "(cặp = (k, lần lặp), k ∈ {10,…,50}; p đã hiệu chỉnh Holm)\n")
    out.append("Ô ghi: chênh lệch trung vị (DA-log − baseline) và ký hiệu mức ý nghĩa "
               "(*** p<0.001, ** p<0.01, * p<0.05, ns: không có ý nghĩa).\n")
    sub = d[d.k >= 10]
    rows = []
    for ds in DS_ORDER:
        s = sub[sub.dataset == ds]
        if s.empty:
            continue
        ours = s[s.method == OURS].set_index(["k", "rep"])
        for metric, lbl in METRICS:
            ps, meds, names = [], [], []
            for b in BASELINES:
                base = s[s.method == b].set_index(["k", "rep"])
                diff = (ours[metric] - base[metric]).dropna()
                if (diff == 0).all():
                    p = 1.0
                else:
                    p = stats.wilcoxon(diff, zero_method="zsplit").pvalue
                ps.append(p)
                meds.append(diff.median())
                names.append(b)
            for b, med, p in zip(names, meds, holm(ps)):
                star = "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "ns"
                rows.append(dict(dataset=ds, metric=lbl, baseline=b, cell=f"{med:+.3g} {star}"))
    t = pd.DataFrame(rows).pivot_table(index=["dataset", "metric"], columns="baseline", values="cell",
                                       aggfunc="first")[BASELINES]
    t = t.reindex([(ds, lbl) for ds in DS_ORDER for _, lbl in METRICS if (ds, lbl) in t.index])
    out.append("| Dataset | Chỉ số | " + " | ".join(BASELINES) + " |\n|---|---|" + "---|" * len(BASELINES))
    for (ds, lbl), r in t.iterrows():
        out.append(f"| {ds} | {lbl} | " + " | ".join(str(v) for v in r.values) + " |")


def when_it_helps(frames, out):
    rows = []
    for d in frames:
        m = d[d.k >= 10].groupby(["model", "dataset", "k", "method"]).mean(numeric_only=True)
        for (model, ds, k), _ in m.groupby(level=[0, 1, 2]):
            im, da = m.loc[(model, ds, k, "CELF-IM")], m.loc[(model, ds, k, OURS)]
            rows.append(dict(model=model, dataset=ds, k=k, imbalance=1 - im.jain,
                             d_jain=da.jain - im.jain, d_p10=da.p10_cov - im.p10_cov,
                             d_reached_any=da.reached_any - im.reached_any,
                             d_reached_spread=da.reached_spread - im.reached_spread,
                             spread_loss=100 * (1 - da.spread / im.spread)))
    w = pd.DataFrame(rows)
    w.to_csv(os.path.join(RESULTS, "when_it_helps.csv"), index=False)
    out.append("\n## Khi nào xét đa dạng có lợi?\n")
    out.append("Mỗi điểm là một bộ (mô hình, dataset, k ≥ 10). Độ lệch của IM = 1 − Jain(CELF-IM).\n")
    out.append("| Tương quan Spearman giữa độ lệch của IM và | ρ | p |\n|---|---:|---:|")
    for col, lbl in [("d_jain", "mức tăng Jain"), ("d_reached_any", "mức tăng # CĐ ≥1 nút"),
                     ("d_reached_spread", "mức tăng # CĐ lan truyền tới"),
                     ("d_p10", "mức tăng độ phủ p10"), ("spread_loss", "spread bị mất (%)")]:
        r = stats.spearmanr(w.imbalance, w[col])
        out.append(f"| {lbl} | {r.statistic:+.2f} | {r.pvalue:.1e} |")


REACH = {"wc": "reached", "ic": "reached_any"}
FAMS = ["DA-log (ours)", "DA-sat (ours)", "CC-DIM-linear", "Welfare (Rahm.'21)"]


def budget_tables(model, out):
    """Matched spread budget (exp_budget): same allowance beta for every family."""
    path = os.path.join(RESULTS, f"budget_{model}.csv")
    if not os.path.exists(path):
        return
    d = pd.read_csv(path)
    reach = REACH[model]
    im = d[d.family == "CELF-IM"].set_index(["dataset", "k", "rep"]).spread
    d["loss"] = 100 * (1 - d.spread / d.set_index(["dataset", "k", "rep"]).index.map(im).values)
    out.append(f"\n## {TAG[model]}: so sánh cùng ngân sách spread β (k = 50, {d.rep.nunique()} lần lặp)\n")
    out.append(f"Ô ghi: # CĐ tiếp cận ({'≥5% nút' if reach == 'reached' else '≥1 nút kỳ vọng'}) / độ phủ p10 / "
               "spread mất thực tế trên mẫu đánh giá (%). Maximin và Comm-Quota không có tham số nên chỉ có một điểm.\n")
    for ds in DS_ORDER:
        s = d[(d.dataset == ds) & (d.k == 50)]
        if s.empty:
            continue
        out.append(f"\n**{ds}**\n\n| β | " + " | ".join(FAMS) + " |\n|---|" + "---|" * len(FAMS))
        for beta in sorted(s.beta.dropna().unique()):
            cells = []
            for fam in FAMS:
                r = s[(s.family == fam) & (s.beta == beta)]
                cells.append(f"{r[reach].mean():.1f} / {r.p10_cov.mean():.3f} / {r.loss.mean():.1f}")
            out.append(f"| {beta:.0%} | " + " | ".join(cells) + " |")
        for fam in ["Maximin (Tsang'19)", "Comm-Quota"]:
            r = s[s.family == fam]
            out.append(f"\n{fam}: {r[reach].mean():.1f} / {r.p10_cov.mean():.3f} / {r.loss.mean():.1f}")
    # paired test at each beta, pairs = (k, rep)
    out.append(f"\n### {TAG[model]}: Wilcoxon cặp DA-log − họ khác, cùng β, chỉ số # CĐ tiếp cận "
               "(k ∈ {20, 50}, Holm)\n")
    rows = []
    for ds in DS_ORDER:
        s = d[d.dataset == ds]
        if s.empty:
            continue
        for beta in sorted(s.beta.dropna().unique()):
            ours = s[(s.family == FAMS[0]) & (s.beta == beta)].set_index(["k", "rep"])[reach]
            ps, meds = [], []
            for fam in FAMS[1:]:
                diff = (ours - s[(s.family == fam) & (s.beta == beta)].set_index(["k", "rep"])[reach]).dropna()
                ps.append(1.0 if (diff == 0).all() else stats.wilcoxon(diff, zero_method="zsplit").pvalue)
                meds.append(diff.mean())
            cells = []
            for med, p in zip(meds, holm(ps)):
                star = "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "ns"
                cells.append(f"{med:+.2f} {star}")
            rows.append(f"| {ds} | {beta:.0%} | " + " | ".join(cells) + " |")
    out.append("Ô ghi: chênh lệch trung bình (DA-log − họ đó) và mức ý nghĩa.\n")
    out.append("| Dataset | β | " + " | ".join(FAMS[1:]) + " |\n|---|---|" + "---|" * (len(FAMS) - 1))
    out.extend(rows)


def certificate_tables(out):
    frames = [pd.read_csv(os.path.join(RESULTS, f"certificate_{m}.csv")) for m in ["wc", "ic"]
              if os.path.exists(os.path.join(RESULTS, f"certificate_{m}.csv"))]
    if not frames:
        return
    c = pd.concat(frames)
    out.append("\n## Chứng nhận xấp xỉ hậu nghiệm\n")
    out.append("Trung bình (min) trên các lần lặp và k ∈ {20, 50}. Online: cận Leskovec et al. (2007) trên mẫu tối ưu. "
               "LP: cận đối ngẫu LP trên mẫu tối ưu. Chứng nhận: F(S_g) ≥ tỷ số · OPT của hàm mục tiêu THẬT, "
               "xác suất ≥ 95%. Cận lý thuyết: 1 − 1/e ≈ 0.632.\n")
    out.append("| Thiết lập | Dataset | Phương pháp | λ̂ | Online (mẫu) | LP (mẫu) | Chứng nhận (thật) |\n"
               "|---|---|---|---:|---:|---:|---:|")
    for (model, ds, meth), r in c.groupby(["model", "dataset", "method"], sort=False):
        f = lambda col: f"{r[col].mean():.3f} ({r[col].min():.3f})"  # noqa: E731
        out.append(f"| {TAG[model]} | {ds} | {meth} | {r.lam.mean():.2f} | {f('sample_ratio_online')} | "
                   f"{f('sample_ratio')} | {f('cert_ratio')} |")
    out.append(f"\nToàn bộ {len(c)} chứng nhận: tỷ số chứng nhận nhỏ nhất {c.cert_ratio.min():.3f}, "
               f"trung vị {c.cert_ratio.median():.3f}; LP trên mẫu nhỏ nhất {c.sample_ratio.min():.3f}.")


def main():
    frames, out = [], ["# Phân tích thống kê\n"]
    for model in ["wc", "ic"]:
        path = os.path.join(RESULTS, f"main_{model}.csv")
        if not os.path.exists(path):
            continue
        d = pd.read_csv(path)
        frames.append(d)
        out.append(f"\n## {TAG[model]}\n")
        summary_tables(d, model, out)
        wilcoxon_tables(d, model, out)
    when_it_helps(frames, out)
    for model in ["wc", "ic"]:
        budget_tables(model, out)
    certificate_tables(out)
    with open(os.path.join(RESULTS, "stats.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("stats.md written")


if __name__ == "__main__":
    main()
