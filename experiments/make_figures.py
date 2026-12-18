"""Figures from results/*.csv -> results/figures (one set per diffusion model where relevant)."""
import os

import numpy as np
import pandas as pd
import plotstyle as ps
from plotstyle import plt
from scipy import stats

from common import FIGURES, RESULTS

LINE_METHODS = ["CELF-IM", "CC-DIM-linear", "Welfare a=-2 (Rahm.'21)", "Maximin (Tsang'19)", "Comm-Quota",
                "Comm-RoundRobin", "DA-sat (ours)", "DA-log (ours)", "DA-log b=10% (ours)"]
DS_LABEL = {"netscience": "NetScience", "email-eu-core": "email-Eu-core", "polblogs": "polblogs",
            "ca-hepph": "ca-HepPh", "epinions": "Epinions"}
# "ic"/"wc" = two edge-probability settings of the same IC model (not two models)
MODEL_LABEL = {"wc": "IC-WC (p = 1/indeg)", "ic": "IC-0.01 (p = 0.01)"}
TAG = {"wc": "IC-WC", "ic": "IC-0.01"}
MARK = {"DA-log (ours)": "o", "DA-log b=10% (ours)": "o", "Comm-RoundRobin": "x", "DA-sat (ours)": "s", "CC-DIM-linear": "^", "CELF-IM": "D",
        "Maximin (Tsang'19)": "*", "Welfare a=-2 (Rahm.'21)": "v"}
# which "communities reached" threshold is informative: >=5% saturates less under IC-WC, >=1 node under IC-0.01
REACH = {"wc": ("reached", "# CĐ có ≥5% nút được kích hoạt"), "ic": ("reached_any", "# CĐ có ≥1 nút kỳ vọng")}


def load(name, model):
    p = os.path.join(RESULTS, f"{name}_{model}.csv")
    return pd.read_csv(p) if os.path.exists(p) else None


def ci(x):
    x = np.asarray(x, float)
    return 0.0 if x.size < 2 else stats.t.ppf(0.975, x.size - 1) * x.std(ddof=1) / np.sqrt(x.size)


def fig_main(model):
    d = load("main", model)
    if d is None:
        return
    base = d[d.method == "CELF-IM"].set_index(["dataset", "k", "rep"]).spread
    d["spread_rel"] = 100 * (d.spread / d.set_index(["dataset", "k", "rep"]).index.map(base).values - 1)
    reach, reach_lbl = REACH[model]
    rows = [("spread_rel", "Spread so với CELF-IM (%)"), (reach, reach_lbl),
            ("p10_cov", "Độ phủ p10 (nhóm yếu)"), ("jain", "Chỉ số công bằng Jain")]
    dsets = ["netscience", "email-eu-core", "ca-hepph", "epinions", "polblogs"]
    fig, axes = plt.subplots(4, 5, figsize=(15.5, 10.5), sharex=True)
    for j, ds in enumerate(dsets):
        for i, (col, ylab) in enumerate(rows):
            ax = axes[i, j]
            for meth in LINE_METHODS:
                s = d[(d.dataset == ds) & (d.method == meth)].groupby("k")[col]
                mu, half = s.mean(), s.apply(ci)
                ours = "ours" in meth
                ax.plot(mu.index, mu.values, color=ps.METHOD_COLOR[meth], lw=2.2 if ours else 1.3,
                        marker=MARK.get(meth), ms=4 if ours else 3, label=meth, zorder=3 if ours else 2)
                ax.fill_between(mu.index, mu - half, mu + half, color=ps.METHOD_COLOR[meth], alpha=0.15, lw=0)
            if i == 0:
                ax.set_title(DS_LABEL[ds], color=ps.INK)
                ax.axhline(0, color=ps.GRAY, lw=0.8)
                lo = d[(d.dataset == ds) & d.method.isin(LINE_METHODS)].groupby(["method", "k"])[col].mean().min()
                ax.set_ylim(max(lo - 3, -60), 3)
            if j == 0:
                ax.set_ylabel(ylab)
            if i == 3:
                ax.set_xlabel("ngân sách k")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=9, bbox_to_anchor=(0.5, -0.015))
    fig.suptitle(f"{MODEL_LABEL[model]}, λ chọn theo ngân sách spread β = 5%; dải màu = khoảng tin cậy 95% "
                 f"({d.rep.nunique()} lần lặp)", color=ps.INK, y=1.0)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(f"{FIGURES}/main_vs_k_{model}.png")
    plt.close(fig)


def fig_pareto(model, k):
    d = load("tradeoff", model)
    if d is None:
        return
    dsets = ["netscience", "email-eu-core", "ca-hepph", "epinions"]
    reach, reach_lbl = REACH[model]
    fig, axes = plt.subplots(3, 4, figsize=(15.5, 9.6))
    for j, ds in enumerate(dsets):
        s0 = d[(d.dataset == ds) & (d.k == k)]
        im = s0[(s0.family == "log") & (s0.param == 0)].spread.iloc[0]
        for i, (col, ylab) in enumerate([(reach, reach_lbl), ("p10_cov", "Độ phủ p10 (nhóm yếu)"),
                                         ("jain", "Chỉ số công bằng Jain")]):
            ax = axes[i, j]
            for fam in ["welfare", "linear", "sat", "log"]:
                s = s0[s0.family == fam].sort_values("param", ascending=fam != "welfare")  # welfare: alpha 0.9 -> -10
                x = 100 * (1 - s.spread / im)
                ax.plot(x, s[col], color=ps.FAMILY_COLOR[fam], marker=ps.FAMILY_MARK[fam], ms=4,
                        lw=2.2 if fam in ("log", "sat") else 1.4, label=ps.FAMILY_LABEL[fam])
            mm = s0[s0.family == "maximin"]
            ax.plot(100 * (1 - mm.spread / im), mm[col], ps.FAMILY_MARK["maximin"], ms=13,
                    color=ps.FAMILY_COLOR["maximin"], mec="white", label=ps.FAMILY_LABEL["maximin"], zorder=5)
            ax.plot(0, s0[(s0.family == "log") & (s0.param == 0)][col].iloc[0], "o", color=ps.INK, ms=6, zorder=6,
                    label="IM thuần")
            if i == 0:
                ax.set_title(f"{DS_LABEL[ds]} (k={k})", color=ps.INK)
            if i == 2:
                ax.set_xlabel("Spread bị mất so với IM thuần (%)")
            if j == 0:
                ax.set_ylabel(ylab)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=6, bbox_to_anchor=(0.5, -0.02),
               title=f"{MODEL_LABEL[model]}. Mỗi đường là một họ phương pháp khi quét tham số của nó; "
                     "càng lên trên và sang trái càng tốt.", title_fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(f"{FIGURES}/pareto_{model}_k{k}.png")
    plt.close(fig)


def fig_lambda():
    d = load("tradeoff", "wc")
    if d is None:
        return
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, (ds, col, ylab) in zip(axes, [("ca-hepph", "reached", "# CĐ có ≥5% nút được kích hoạt"),
                                          ("ca-hepph", "min_cov", "Độ phủ nhóm thấp nhất"),
                                          ("email-eu-core", "jain", "Chỉ số công bằng Jain")]):
        for h in ["linear", "sat", "log"]:
            s = d[(d.dataset == ds) & (d.k == 50) & (d.family == h)].sort_values("param")
            ax.plot(s.param, s[col], color=ps.H_COLOR[h], marker=ps.FAMILY_MARK[h], ms=4, label=ps.H_LABEL[h])
        ax.set_xlabel("λ")
        ax.set_ylabel(ylab)
        ax.set_title(f"{DS_LABEL[ds]}, k=50, IC-WC", color=ps.INK)
    axes[0].legend(loc="lower center")
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/lambda_sensitivity.png")
    plt.close(fig)


def fig_normalization():
    """Spread loss as a function of lambda: raw sigma/n normalisation vs scale-free."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    for ax, fam, title in [(axes[0], "log-raw", "Chuẩn hoá cũ: σ/n"),
                           (axes[1], "log", "Chuẩn hoá không phụ thuộc thang đo (đề xuất)")]:
        i = 0
        for model, ls in [("wc", "-"), ("ic", "--")]:
            d = load("tradeoff", model)
            if d is None:
                continue
            for c, ds in enumerate(["netscience", "email-eu-core", "ca-hepph", "epinions"]):
                s = d[(d.dataset == ds) & (d.k == 50) & (d.family == fam)].sort_values("param")
                im = d[(d.dataset == ds) & (d.k == 50) & (d.family == "log") & (d.param == 0)].spread.iloc[0]
                ax.plot(s.param, 100 * (1 - s.spread / im), ls=ls, color=ps.SLOTS[c], marker="o", ms=3,
                        label=f"{DS_LABEL[ds]} - {TAG[model]}")
                i += 1
        ax.set_title(title, color=ps.INK)
        ax.set_xlabel("λ")
    axes[0].set_ylabel("Spread bị mất so với IM thuần (%)")
    axes[1].legend(loc="upper left", fontsize=7, ncol=2, title="nét liền: IC-WC, nét đứt: IC-0.01", title_fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/normalization.png")
    plt.close(fig)


def fig_sensitivity():
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.4))
    for row, model in enumerate(["wc", "ic"]):
        d = load("sensitivity", model)
        if d is None:
            continue
        reach, reach_lbl = REACH[model]
        for col_i, (h, key, lbl) in enumerate([("log", "eps", "ε của h_log (thang log)"),
                                               ("sat", "tau", "τ của h_sat (thang log)")]):
            ax = axes[row, col_i]
            for c, ds in enumerate(dict.fromkeys(d.dataset)):
                s = d[(d.dataset == ds) & (d.h == h)].groupby("value")["p10_cov"]
                mu = s.mean()
                ax.errorbar(mu.index, mu.values, yerr=s.apply(ci).values, color=ps.SLOTS[c], marker="o", ms=4,
                            capsize=2, label=DS_LABEL[ds])
            ax.set_xscale("log")
            ax.set_xlabel(lbl)
            ax.set_ylabel(f"Độ phủ p10 ({TAG[model]})")
            if key == "eps":
                ax.axvline(0.01, color=ps.GRAY, lw=0.8, ls=":")
            else:
                ax.axvline(0.3, color=ps.GRAY, lw=0.8, ls=":")
    axes[0, 0].legend(loc="best")
    fig.suptitle("Độ nhạy theo tham số hình dạng (k = 50, λ = 0.5); đường chấm = giá trị mặc định", color=ps.INK)
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/sensitivity.png")
    plt.close(fig)


def fig_when():
    p = os.path.join(RESULTS, "when_it_helps.csv")
    if not os.path.exists(p):
        return
    w = pd.read_csv(p)
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.9))
    for ax, (col, lbl) in zip(axes, [("d_reached_any", "Tăng # CĐ có ≥1 nút kỳ vọng"),
                                     ("d_jain", "Tăng chỉ số Jain"), ("spread_loss", "Spread bị mất (%)")]):
        for c, ds in enumerate(["netscience", "email-eu-core", "polblogs", "ca-hepph", "epinions"]):
            for model, mk in [("wc", "o"), ("ic", "^")]:
                s = w[(w.dataset == ds) & (w.model == model)]
                ax.scatter(s.imbalance, s[col], color=ps.SLOTS[c], marker=mk, s=28,
                           label=f"{DS_LABEL[ds]}" if model == "wc" else None, edgecolor="white", lw=0.5)
        r = stats.spearmanr(w.imbalance, w[col])
        ax.set_title(f"{lbl}\nSpearman $r_s$ = {r.statistic:+.2f}", color=ps.INK)
        ax.set_xlabel("Độ lệch của IM thuần = 1 − Jain(CELF-IM)")
        ax.axhline(0, color=ps.GRAY, lw=0.8)
    axes[0].legend(loc="upper left", fontsize=7, title="tròn: IC-WC, tam giác: IC-0.01", title_fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/when_it_helps.png")
    plt.close(fig)


def fig_runtime():
    d = pd.read_csv(f"{RESULTS}/runtime.csv")
    order = ["Greedy-MC", "CELF-MC", "Greedy-RIS", "CELF-RIS"]
    cols = {"Greedy-MC": ps.SLOTS[1], "CELF-MC": ps.SLOTS[3], "Greedy-RIS": ps.SLOTS[2], "CELF-RIS": ps.SLOTS[0]}
    groups = [(ds, ob) for ds in ["netscience", "email-eu-core"] for ob in ["IM", "DA-log"]]
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    x = np.arange(len(groups))
    w = 0.2
    for ax, col, ylab in [(axes[0], "time", "Thời gian (giây, thang log)"),
                          (axes[1], "evals", "Số lần đánh giá lợi ích biên")]:
        for i, meth in enumerate(order):
            vals = [d[(d.dataset == ds) & (d.objective == ob) & (d.method == meth)][col].iloc[0] for ds, ob in groups]
            b = ax.bar(x + (i - 1.5) * w, vals, w * 0.9, color=cols[meth], label=meth)
            ax.bar_label(b, labels=[f"{v:.3g}" if col == "time" else f"{v:,.0f}" for v in vals],
                         fontsize=6, color=ps.INK2, padding=1, rotation=90)
        ax.set_xticks(x, [f"{DS_LABEL[ds]}\n{ob} (k={d[d.dataset == ds].k.iloc[0]})" for ds, ob in groups])
        ax.set_ylabel(ylab)
        ax.set_yscale("log")
    axes[0].legend(loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/runtime.png")
    plt.close(fig)


def fig_reuse():
    d = pd.read_csv(f"{RESULTS}/reuse_timing.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    dsets = list(dict.fromkeys(d.dataset))
    x = np.arange(len(d.theta.unique()))
    w = 0.26
    for i, ds in enumerate(dsets):
        s = d[d.dataset == ds].sort_values("theta")
        b = axes[0].bar(x + (i - 1) * w, s.speedup, w * 0.9, color=ps.SLOTS[i], label=DS_LABEL[ds])
        axes[0].bar_label(b, labels=[f"×{v:.1f}" for v in s.speedup], fontsize=7, color=ps.INK2, padding=2)
        axes[1].plot(s.theta, s.t_naive, color=ps.SLOTS[i], ls="--", marker="o", ms=4)
        axes[1].plot(s.theta, s.t_reuse, color=ps.SLOTS[i], marker="o", ms=4, label=DS_LABEL[ds])
    axes[0].set_xticks(x, [f"θ = {t:,}" for t in sorted(d.theta.unique())])
    axes[0].set_ylabel("Tăng tốc (naive / reuse)")
    axes[0].set_title("Quét 11 giá trị λ, k = 50", color=ps.INK)
    axes[0].legend(loc="upper left")
    axes[1].set_xscale("log")
    axes[1].set_xlabel("Số RR set θ")
    axes[1].set_ylabel("Thời gian (giây)")
    axes[1].set_title("Nét liền: dùng lại mẫu, nét đứt: sinh lại mẫu cho từng λ", color=ps.INK)
    axes[1].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/reuse.png")
    plt.close(fig)


def fig_robustness():
    d = pd.read_csv(f"{RESULTS}/robustness.csv")
    d["resolution"] = d.resolution.fillna(0)
    sel = [("CELF-IM", "-", 0, "CELF-IM (không xét cộng đồng)", ps.METHOD_COLOR["CELF-IM"], "-"),
           ("CC-DIM-linear", "louvain", 3.0, "CC-DIM-linear, Louvain r=3", ps.METHOD_COLOR["CC-DIM-linear"], "-"),
           ("DA-log", "louvain", 1.0, "DA-log, Louvain r=1 (≈7 cộng đồng)", ps.SLOTS[6], "--"),
           ("DA-log", "louvain", 3.0, "DA-log, Louvain r=3 (≈40 cộng đồng)", ps.SLOTS[6], "-"),
           ("DA-log", "composite (multi-resolution)", 0, "DA-log, composite 9 phân hoạch", ps.SLOTS[3], "-"),
           ("DA-log", "truth (oracle)", 0, "DA-log, nhãn phòng ban thật (oracle)", ps.METHOD_COLOR["DA-log (ours)"], "-")]
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    for ax, col, ylab in [(axes[0], "min_cov", "Độ phủ phòng ban thấp nhất"), (axes[1], "spread", "Spread")]:
        for meth, part, r, lab, c, ls in sel:
            s = d[(d.method == meth) & (d.partition == part) & (d.resolution == r)].groupby("k")[col].mean()
            ax.plot(s.index, s.values, color=c, ls=ls, marker="o", ms=3.5, label=lab)
        ax.set_xlabel("ngân sách k")
        ax.set_ylabel(ylab)
    axes[0].set_title("email-Eu-core (IC-WC): đánh giá trên 42 phòng ban thật", color=ps.INK)
    axes[0].legend(loc="upper left", fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/robustness.png")
    plt.close(fig)


BUDGET_FAMS = [("DA-log (ours)", "log"), ("DA-sat (ours)", "sat"), ("CC-DIM-linear", "linear"),
               ("Welfare (Rahm.'21)", "welfare")]


def fig_budget():
    """Matched spread budget: communities reached vs realised spread loss, one curve per family (beta 1..20%).
    Panels where every method already reaches every community (NetScience/email/Epinions/polblogs under IC-WC)
    are left out; their tables are in stats.md."""
    panels = [("wc", "ca-hepph"), ("ic", "netscience"), ("ic", "email-eu-core"), ("ic", "ca-hepph"), ("ic", "epinions")]
    fig, axes = plt.subplots(1, len(panels), figsize=(17, 3.9))
    data = {m: load("budget", m) for m in ["wc", "ic"]}
    for ax, (model, ds) in zip(axes, panels):
        d = data[model]
        if d is None:
            continue
        reach, reach_lbl = REACH[model]
        im = d[d.family == "CELF-IM"].set_index(["dataset", "k", "rep"]).spread
        d = d.assign(loss=100 * (1 - d.spread / d.set_index(["dataset", "k", "rep"]).index.map(im).values))
        s = d[(d.dataset == ds) & (d.k == 50)]
        for fam, key in BUDGET_FAMS:
            g = s[s.family == fam].groupby("beta")[["loss", reach]].mean()
            ax.plot(g.loss, g[reach], color=ps.FAMILY_COLOR[key], marker=ps.FAMILY_MARK[key], ms=4,
                    lw=2.2 if key == "log" else 1.4, label=fam)
        for fam, mk, col in [("Maximin (Tsang'19)", "*", ps.FAMILY_COLOR["maximin"]),
                             ("Comm-Quota", "P", ps.METHOD_COLOR["Comm-Quota"])]:
            r = s[s.family == fam]
            ax.plot(r.loss.mean(), r[reach].mean(), mk, ms=12 if mk == "*" else 8, color=col, mec="white",
                    label=fam, zorder=5)
        r = s[s.family == "CELF-IM"]
        ax.plot(0, r[reach].mean(), "o", color=ps.INK, ms=6, zorder=6, label="IM thuần")
        ax.set_title(f"{DS_LABEL[ds]}, {TAG[model]} (k=50)", color=ps.INK)
        ax.set_xlabel("Spread mất thực tế (%)")
        ax.set_ylabel(reach_lbl)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=7, bbox_to_anchor=(0.5, -0.06),
               title="Mỗi đường: một họ phương pháp với ngân sách β = 1%, 2%, 5%, 10%, 20% (chọn tham số trên mẫu "
                     "tối ưu, đo trên mẫu đánh giá). Càng lên trên và sang trái càng tốt.", title_fontsize=8)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(f"{FIGURES}/budget.png")
    plt.close(fig)


def fig_certificate():
    """Certified approximation ratios vs the worst-case 1 - 1/e."""
    frames = [load("certificate", m) for m in ["wc", "ic"]]
    frames = [f for f in frames if f is not None]
    if not frames:
        return
    c = pd.concat(frames)
    order = [(m, ds) for m in ["wc", "ic"] for ds in ["netscience", "email-eu-core", "polblogs", "ca-hepph", "epinions"]
             if ((c.model == m) & (c.dataset == ds)).any()]
    meths = [("CELF-IM", ps.METHOD_COLOR["CELF-IM"]), ("CC-DIM-linear", ps.METHOD_COLOR["CC-DIM-linear"]),
             ("DA-log (ours)", ps.METHOD_COLOR["DA-log (ours)"])]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    for ax, (col, title) in zip(axes, [("sample_ratio_online", "Cận online (Leskovec 2007), trên mẫu tối ưu"),
                                       ("sample_ratio", "Cận đối ngẫu LP, trên mẫu tối ưu"),
                                       ("cert_ratio", "Chứng nhận cho hàm mục tiêu thật (xác suất ≥ 95%)")]):
        x = np.arange(len(order))
        for i, (meth, colr) in enumerate(meths):
            mu = [c[(c.model == m) & (c.dataset == ds) & (c.method == meth)][col].mean() for m, ds in order]
            lo = [c[(c.model == m) & (c.dataset == ds) & (c.method == meth)][col].min() for m, ds in order]
            ax.errorbar(x + (i - 1) * 0.22, mu, yerr=[np.subtract(mu, lo), np.zeros(len(mu))], fmt="o", ms=5,
                        color=colr, capsize=2, label=meth)
        ax.axhline(1 - 1 / np.e, color=ps.GRAY, ls="--", lw=1)
        ax.text(len(order) - 0.5, 1 - 1 / np.e + 0.01, "1 − 1/e", ha="right", va="bottom", color=ps.INK2, fontsize=8)
        ax.set_xticks(x, [f"{DS_LABEL[ds]} ({TAG[m]})" for m, ds in order], rotation=60, ha="right", fontsize=7)
        ax.set_title(title, color=ps.INK)
        ax.set_ylim(0.55, 1.01)
    axes[0].set_ylabel("Tỷ số được bảo đảm (chấm: TB, vạch: min)")
    axes[0].legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(f"{FIGURES}/certificate.png")
    plt.close(fig)


if __name__ == "__main__":
    for old in ["main_vs_k.png", "pareto_k20.png", "pareto_k50.png"]:
        p = os.path.join(FIGURES, old)
        if os.path.exists(p):
            os.remove(p)
    for model in ["wc", "ic"]:
        fig_main(model)
        for k in [20, 50]:
            fig_pareto(model, k)
    fig_lambda()
    fig_normalization()
    fig_sensitivity()
    fig_when()
    fig_runtime()
    fig_robustness()
    fig_reuse()
    fig_budget()
    fig_certificate()
    print("figures written")
