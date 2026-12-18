"""Shared matplotlib style: fixed method -> color mapping, thin marks, recessive grid."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# categorical slots in fixed order (validated reference palette, light mode)
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
GRAY = "#8a8985"
INK, INK2 = "#0b0b0b", "#52514e"

# colour follows the method, never its rank
METHOD_COLOR = {
    "DA-log (ours)": SLOTS[0],
    "DA-log b=10% (ours)": "#7fb0ea",
    "CELF-IM": SLOTS[1],
    "CC-DIM-linear": SLOTS[2],
    "DA-sat (ours)": SLOTS[3],
    "Maximin (Tsang'19)": SLOTS[4],
    "Welfare a=-2 (Rahm.'21)": SLOTS[5],
    "Comm-Quota": SLOTS[6],
    "Comm-RoundRobin": SLOTS[7],
    "Welfare a=0.5 (Rahm.'21)": "#9fd39f",
    "Degree": "#6b6a66",
    "PageRank": "#a3a29c",
    "IMM": GRAY,
    "Random": "#c3c2b7",
}
# trade-off families (exp_tradeoff) -> colour of the corresponding method
FAMILY_COLOR = {"log": SLOTS[0], "linear": SLOTS[2], "sat": SLOTS[3], "welfare": SLOTS[5],
                "maximin": SLOTS[4], "log-raw": GRAY}
FAMILY_LABEL = {"log": "DA-log (ours), quét λ", "linear": "CC-DIM-linear, quét λ", "sat": "DA-sat (ours), quét λ",
                "welfare": "Welfare (Rahmattalabi'21), quét α", "maximin": "Maximin (Tsang'19)",
                "log-raw": "DA-log, chuẩn hoá σ/n (cũ)"}
FAMILY_MARK = {"log": "o", "linear": "^", "sat": "s", "welfare": "v", "maximin": "*", "log-raw": "."}
H_COLOR = {"log": SLOTS[0], "linear": SLOTS[2], "sat": SLOTS[3]}
H_LABEL = {"log": "DA-log (ours)", "linear": "CC-DIM-linear", "sat": "DA-sat (ours)"}

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": "#e6e5e0", "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2, "lines.markersize": 5,
    "legend.frameon": False, "legend.fontsize": 8,
})
