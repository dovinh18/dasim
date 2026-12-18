"""Single source of truth for every tunable parameter of the project.

Batch experiments (experiments/common.py), the web API (server/) and the user interface all read
their defaults, grids, limits, dataset and method lists from here; nothing else defines them.

Every value can be overridden by an environment variable  DASIM_<GROUP>_<FIELD>  (e.g.
DASIM_DIFFUSION_P_IC=0.02, DASIM_EXPERIMENT_K_LIST=5,10,20). Overrides are type- and range-checked when
this module is imported, so the process must be restarted to pick them up. `public_config()` is what
`GET /api/config` serves, so the Parameters page always shows the values actually in force.

This module must stay free of imports from the rest of src/ (src/* import it).
"""
from __future__ import annotations

import hashlib
import json
import os

SOURCE_DEFAULT, SOURCE_ENV = "mặc định", "biến môi trường"


def _cast(raw: str, like):
    if isinstance(like, bool):
        return raw.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(like, int):
        return int(raw)
    if isinstance(like, float):
        return float(raw)
    if isinstance(like, tuple):
        t = type(like[0]) if like else float
        return tuple(t(x) for x in raw.split(",") if x.strip())
    return raw


class _Group:
    """A named group of parameters: attributes hold the values, `items` hold their documentation."""

    def __init__(self, name: str, title: str, affects_results: bool = True):
        self._name, self._title, self._items, self._affects = name, title, [], affects_results

    def add(self, field: str, default, label: str, desc: str, used_in: str = "", unit: str = "",
            lo=None, hi=None, result: bool | None = None):
        """`result=False` marks values that never change the numbers in results/*.csv (threads, UI lists, limits);
        they are left out of the fingerprint."""
        env = f"DASIM_{self._name.upper()}_{field.upper()}"
        value, source = default, SOURCE_DEFAULT
        if env in os.environ:
            value, source = _cast(os.environ[env], default), SOURCE_ENV
        if lo is not None or hi is not None:
            for v in (value if isinstance(value, tuple) else (value,)):
                if (lo is not None and v < lo) or (hi is not None and v > hi):
                    raise ValueError(f"{env}={value!r} outside [{lo}, {hi}]")
        setattr(self, field, value)
        self._items.append(dict(key=f"{self._name}.{field}", field=field, label=label, desc=desc, used_in=used_in,
                                unit=unit, value=list(value) if isinstance(value, tuple) else value,
                                default=list(default) if isinstance(default, tuple) else default, source=source, env=env,
                                lo=lo, hi=hi, affects_results=self._affects if result is None else result))
        return value

    def public(self):
        return dict(name=self._name, title=self._title, items=self._items)


_GROUPS: list[_Group] = []


def _group(name: str, title: str, affects_results: bool = True) -> _Group:
    g = _Group(name, title, affects_results)
    _GROUPS.append(g)
    return g


# ───────────────────────────────────────────────────────────────── diffusion
DIFFUSION = _group("diffusion", "Mô hình khuếch tán (IC)")
DIFFUSION.add("p_ic", 0.01, "p (IC-0.01)", "Xác suất cạnh đồng nhất trong mô hình Independent Cascade (Kempe et al., 2003).",
              "graphs.Graph.build", lo=1e-6, hi=1.0)
DIFFUSION.add("models", ("wc", "ic"), "Cách gán xác suất (IC)", "Cả hai đều là mô hình IC. wc = IC-WC: p(u→v) = 1/indeg(v) (như CC-DIM). ic = IC-0.01: p đồng nhất.", "graphs.Graph.build")

# ───────────────────────────────────────────────────────────────── sampling
SAMPLING = _group("sampling", "Mẫu RIS (Reverse Influence Sampling)")
SAMPLING.add("theta_wc_min", 50_000, "θ_opt tối thiểu (WC)", "θ_opt(WC) = max(giá trị này, hệ số·n).", "config.theta_opt", "RR-set", lo=100)
SAMPLING.add("theta_wc_per_node", 2, "Hệ số n của θ_opt (WC)", "θ_opt(WC) = max(θ_min, hệ số·n).", "config.theta_opt", lo=0)
SAMPLING.add("theta_ic", 200_000, "θ_opt (IC-0.01)", "Số RR-set của mẫu tối ưu R_tr dưới IC-0.01.", "config.theta_opt", "RR-set", lo=100)
SAMPLING.add("min_per_stratum", 200, "Tối thiểu RR-set mỗi cộng đồng (R_tr)", "Mỗi tầng (cộng đồng) có ít nhất chừng này RR-set.", "ris.RRCollection", lo=1)
SAMPLING.add("eval_wc_mult", 4, "Mẫu đánh giá R_te (WC) = hệ số·θ_opt", "R_te độc lập với R_tr và lớn hơn để đo chỉ số.", "config.eval_spec", lo=1)
SAMPLING.add("eval_wc_min_per_stratum", 2_000, "R_te (WC): tối thiểu mỗi tầng", "Mỗi tầng (cộng đồng) trong mẫu đánh giá R_te dưới WC có ít nhất chừng này RR-set.", "config.eval_spec", "RR-set", lo=1)
SAMPLING.add("eval_ic_theta", 2_000_000, "R_te (IC-0.01): θ", "Dưới IC-0.01 độ phủ nhỏ (~1%) nên cần mẫu đánh giá lớn.", "config.eval_spec", "RR-set", lo=1000)
SAMPLING.add("eval_ic_min_per_stratum", 20_000, "R_te (IC-0.01): tối thiểu mỗi tầng", "Mỗi tầng (cộng đồng) trong mẫu đánh giá R_te dưới IC-0.01 có ít nhất chừng này RR-set để ước lượng ổn định σ_j.", "config.eval_spec", "RR-set", lo=1)
SAMPLING.add("live_eval_ic_theta", 400_000, "R_te (IC-0.01) khi chạy live", "Nhỏ hơn bản batch để chạy live nhanh.", "server.jobs", "RR-set", lo=1000)
SAMPLING.add("check_seed_offset", 5000, "Lệch hạt giống của R_val", "R_val (mẫu kiểm tra) dùng hạt giống = hạt giống R_tr + giá trị này.", "experiments.common.setup")
SAMPLING.add("eval_seed", 999, "Hạt giống R_te", "Hạt giống RNG của mẫu đánh giá R_te (dùng chung cho mọi phương pháp, độc lập với R_tr và R_val).", "experiments.common.eval_sample")
SAMPLING.add("chunk", 20_000, "Khối sinh RR-set", "Số gốc mỗi luồng RNG; cố định để kết quả không phụ thuộc số luồng.", "sampling.rr_sets", "gốc", lo=1)
SAMPLING.add("threads", 16, "Số luồng sinh RR-set", "Chỉ ảnh hưởng tốc độ, không ảnh hưởng kết quả. (RR_THREADS cũng được chấp nhận)", "sampling.rr_sets", lo=1, result=False)
if "RR_THREADS" in os.environ and "DASIM_SAMPLING_THREADS" not in os.environ:
    SAMPLING.threads = int(os.environ["RR_THREADS"])
    SAMPLING._items[-1].update(value=SAMPLING.threads, source=SOURCE_ENV, env="RR_THREADS")

# ───────────────────────────────────────────────────────────────── objective
OBJECTIVE = _group("objective", "Hàm mục tiêu")
OBJECTIVE.add("eps", 0.01, "ε (h = log)", "h(x) = ln(1+x/ε)/ln(1+1/ε). ε nhỏ ⇒ lõm mạnh.", "objective.make_h", lo=1e-6, hi=10)
OBJECTIVE.add("eps_choices", (0.001, 0.01, 0.1, 1.0), "Các ε cho ô chọn", "Giá trị cho phép chọn trên giao diện.", "frontend", lo=1e-6, result=False)
OBJECTIVE.add("tau", 0.3, "τ (h = sat)", "h(x) = min(x, τ)/τ. τ phải nhỏ hơn độ phủ đạt được.", "objective.make_h", lo=1e-3, hi=1)
OBJECTIVE.add("tau_choices", (0.05, 0.1, 0.3, 0.5), "Các τ cho ô chọn", "Giá trị cho phép chọn trên giao diện.", "frontend", lo=1e-3, hi=1, result=False)
OBJECTIVE.add("alpha", 0.5, "α mặc định (h = power)", "Welfare-α (Rahmattalabi et al., 2021) với α < 1, α ≠ 0.", "objective.make_h", hi=0.999)
OBJECTIVE.add("welfare_alphas", (0.5, -2.0), "α của hai baseline Welfare", "Hai biến thể trong bảng so sánh.", "config.METHODS", hi=0.999)
OBJECTIVE.add("reach_threshold", 0.05, "Ngưỡng “cộng đồng đạt”", "Cột “# CĐ ≥5%”: tỷ lệ thành viên kích hoạt tối thiểu.", "metrics.summarize", lo=0, hi=1)
OBJECTIVE.add("coef", "uniform", "Trọng số cộng đồng", "uniform: c = 1/J (mỗi cộng đồng một phiếu). size: ∝ kích thước.", "objective.Objective")

# ───────────────────────────────────────────────────────────────── lambda / budget
LAMBDA = _group("lambda", "Chọn λ theo ngân sách spread")
LAMBDA.add("grid", tuple(round(0.05 * i, 2) for i in range(1, 20)), "Lưới λ", "Mỗi giá trị chạy một CELF trên cùng một mẫu RR.", "algorithms.lambda_path", lo=0, hi=1)
LAMBDA.add("beta_main", 0.05, "β chính", "λ lớn nhất mà spread (đo trên R_val) còn ≥ (1−β) spread của greedy-IM.", "algorithms.budget_lambda", lo=0, hi=0.9)
LAMBDA.add("beta_alt", 0.10, "β phụ", "Điểm vận hành thứ hai trong bảng chính.", "algorithms.budget_lambda", lo=0, hi=0.9)
LAMBDA.add("beta_choices", (0.01, 0.02, 0.05, 0.1, 0.2), "Các β trong thí nghiệm ngân sách", "Các mức ngân sách hao hụt spread β được quét để so sánh các họ phương pháp ở cùng mức mất spread.", "experiments.exp_budget", lo=0, hi=0.9)
LAMBDA.add("lambda_side", 0.5, "λ cố định (thí nghiệm phụ)", "Độ nhạy ε/τ, robustness, tái sử dụng mẫu.", "experiments.common", lo=0, hi=1)

# ───────────────────────────────────────────────────────────────── algorithms
ALGO = _group("algo", "Thuật toán")
ALGO.add("imm_eps", 0.5, "IMM: ε", "Sai số của IMM (Tang et al., 2015).", "algorithms.imm", lo=0.01, hi=1)
ALGO.add("imm_ell", 1.0, "IMM: ℓ", "Xác suất thành công 1 − n^−ℓ.", "algorithms.imm", lo=0.1)
ALGO.add("saturate_iters", 12, "Maximin: số vòng nhị phân", "SATURATE (Krause et al., 2008).", "algorithms.maximin_saturate", lo=1)
ALGO.add("pagerank_alpha", 0.85, "PageRank: α", "Hệ số giảm chấn (damping) của bước đi ngẫu nhiên trên đồ thị đảo chiều cạnh; xác suất nhảy đều là 1 − α.", "algorithms.pagerank_seeds", lo=0, hi=1)
ALGO.add("pagerank_iters", 100, "PageRank: số vòng tối đa", "Số vòng lặp lũy thừa tối đa khi tính PageRank (dừng sớm khi chuẩn L1 thay đổi < 10⁻¹⁰).", "algorithms.pagerank_seeds", lo=1)
ALGO.add("mc_greedy_runs", 200, "Greedy-MC: số mô phỏng mỗi ứng viên", "Số cascade Monte Carlo để ước lượng F(S ∪ {v}) cho mỗi ứng viên (dùng chung số ngẫu nhiên trong cùng bước chọn).", "algorithms.greedy_mc", lo=1)
ALGO.add("mc_threads", 16, "Số luồng Monte Carlo", "Số luồng chạy song song khi ước lượng bằng Monte Carlo (Greedy-MC, CELF-MC); chỉ ảnh hưởng tốc độ.", "algorithms", lo=1, result=False)

CERT = _group("certificate", "Chứng nhận xấp xỉ hậu nghiệm")
CERT.add("delta", 0.05, "δ", "Độ tin cậy 1 − δ.", "certify.certificate", lo=1e-6, hi=0.5)
CERT.add("iters1", 300, "Vòng LP đối ngẫu (tìm neo)", "Số bước dưới-đạo-hàm chiếu tối đa trên R_tr để tối ưu đồng thời nghiệm đối ngẫu LP và điểm neo tiếp tuyến a*.", "certify.certificate", lo=1)
CERT.add("iters2", 150, "Vòng LP đối ngẫu (mẫu độc lập)", "Số bước dưới-đạo-hàm chiếu tối đa trên mẫu độc lập R_te (cố định điểm neo a* từ R_tr) để lấy cận trên của OPT (CERT_ITERS cũng được chấp nhận).", "certify.certificate", lo=1)

# ───────────────────────────────────────────────────────────────── experiments
EXPERIMENT = _group("experiment", "Thiết kế thí nghiệm batch")
EXPERIMENT.add("k_list", (1, 5, 10, 20, 30, 40, 50), "Các ngân sách k", "Các quy mô tập seed |S| = k được đánh giá trong bảng kết quả chính.", "experiments.exp_main", lo=1)
EXPERIMENT.add("repeats", 10, "Số lần lặp độc lập", "Mỗi lần dùng một mẫu RR khác; báo cáo trung bình ± CI 95% (t).", "experiments.common", lo=1)
EXPERIMENT.add("robustness_repeats", 3, "Số lần lặp (robustness)", "Số mẫu RIS độc lập lặp lại khi tối ưu trên cộng đồng Louvain và đo độ phủ trên nhãn thật.", "experiments.exp_robustness", lo=1)
EXPERIMENT.add("sensitivity_repeats_max", 5, "Số lần lặp tối đa (độ nhạy)", "Số lần lặp độc lập tối đa trong thí nghiệm độ nhạy: min(repeats, giá trị này).", "experiments.exp_sensitivity", lo=1)
EXPERIMENT.add("sensitivity_k", 50, "k cho thí nghiệm độ nhạy", "Ngân sách k cố định khi quét độ nhạy theo tham số ε (của h = log) và τ (của h = sat).", "experiments.exp_sensitivity", lo=1)
EXPERIMENT.add("tradeoff_k", (20, 50), "k cho Pareto / ngân sách / chứng nhận", "Các ngân sách k dùng chung cho thí nghiệm đường biên Pareto, ngân sách β và chứng nhận hậu nghiệm.", "experiments.exp_tradeoff, exp_budget, exp_certificate", lo=1)
EXPERIMENT.add("alpha_grid", (0.9, 0.5, 0.0, -0.5, -1.0, -2.0, -5.0, -10.0), "Lưới α của Welfare (Pareto, ngân sách)", "Các giá trị α của hàm phúc lợi Welfare-α (α = 0 dùng hàm log); α càng âm càng ưu tiên cộng đồng yếu thế.", "experiments.exp_tradeoff, exp_budget", hi=0.999)
EXPERIMENT.add("tradeoff_lambdas", tuple(round(0.1 * i, 2) for i in range(10)), "Lưới λ của thí nghiệm Pareto", "Các giá trị λ quét trên cùng một mẫu RR để dựng đường cong đánh đổi spread – đa dạng.", "experiments.exp_tradeoff", lo=0, hi=1)
EXPERIMENT.add("eps_grid", (0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0), "Lưới ε (độ nhạy)", "Các giá trị ε của hàm h_log(x) = ln(1+x/ε)/ln(1+1/ε) được quét trong thí nghiệm độ nhạy.", "experiments.exp_sensitivity", lo=1e-6)
EXPERIMENT.add("tau_grid", (0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0), "Lưới τ (độ nhạy)", "Các ngưỡng bão hòa τ của hàm h_sat(x) = min(x, τ)/τ được quét trong thí nghiệm độ nhạy.", "experiments.exp_sensitivity", lo=1e-3, hi=1)
EXPERIMENT.add("reuse_lambdas_n", 11, "Số giá trị λ (thí nghiệm tái sử dụng mẫu)", "λ cách đều trong [0, 1].", "experiments.exp_reuse", lo=2)
EXPERIMENT.add("reuse_thetas", (100_000, 300_000, 1_000_000), "θ trong thí nghiệm tái sử dụng mẫu", "Các kích thước mẫu θ để so sánh thời gian tái sử dụng một mẫu phân tầng với việc sinh mẫu riêng cho từng λ.", "experiments.exp_reuse", "RR-set", lo=1000)
EXPERIMENT.add("reuse_k", 50, "k trong thí nghiệm tái sử dụng mẫu", "Ngân sách k dùng khi đo thời gian chọn seed trên toàn lưới λ trong thí nghiệm tái sử dụng mẫu.", "experiments.exp_reuse", lo=1)
EXPERIMENT.add("robust_ks", (5, 10, 20, 30, 50), "k trong thí nghiệm robustness", "Các ngân sách k được chạy trong thí nghiệm kiểm tra độ bền theo phân hoạch cộng đồng.", "experiments.exp_robustness", lo=1)
EXPERIMENT.add("robust_resolutions", (1.0, 2.0, 3.0), "Độ phân giải Louvain γ (robustness)", "Các hệ số độ phân giải γ của Louvain để tạo phân hoạch cộng đồng ở nhiều mức độ mịn khác nhau.", "experiments.exp_robustness", lo=0.1)
EXPERIMENT.add("robust_louvain_seeds", (0, 1, 2), "Hạt giống Louvain (robustness)", "Các hạt giống ngẫu nhiên của Louvain ở mỗi độ phân giải γ (dùng cho cả phân hoạch đơn và phân hoạch tổ hợp).", "experiments.exp_robustness", lo=0)
EXPERIMENT.add("toy_mc_runs", 50_000, "Số mô phỏng MC (ví dụ đồ chơi)", "Số mô phỏng Monte Carlo để tính xác suất kích hoạt nút và độ phủ cộng đồng trên mạng ví dụ đồ chơi.", "experiments.exp_toy", lo=100)
EXPERIMENT.add("certificate_repeats", 5, "Số lần lặp (chứng nhận)", "Biến môi trường CERT_REPS cũng được chấp nhận.", "experiments.exp_certificate", lo=1)

# ───────────────────────────────────────────────────────────────── live limits
LIVE = _group("live", "Giới hạn khi chạy trực tiếp (server)", affects_results=False)
LIVE.add("max_jobs", 2, "Số job đồng thời", "Giữ máy không bị nghẽn.", "server.jobs", lo=1, hi=8)
LIVE.add("max_k", 50, "k tối đa", "Giới hạn trên của ngân sách k cho một job chạy trực tiếp từ giao diện.", "server.jobs", lo=1)
LIVE.add("max_reps", 5, "Số lần lặp tối đa", "Số lần lặp độc lập tối đa cho mỗi lần chạy trực tiếp trên server.", "server.jobs", lo=1)
LIVE.add("max_theta", 2_000_000, "θ tối đa", "Kích thước mẫu tối ưu R_tr tối đa cho phép khi chạy trực tiếp.", "server.jobs", "RR-set", lo=1000)
LIVE.add("max_theta_eval", 3_000_000, "θ đánh giá tối đa", "Kích thước mẫu đánh giá R_te tối đa cho phép khi chạy trực tiếp.", "server.jobs", "RR-set", lo=1000)
LIVE.add("default_k", 20, "k mặc định", "Giá trị ngân sách k khởi tạo mặc định trên trang Chạy thực nghiệm.", "frontend", lo=1)
LIVE.add("default_reps", 3, "Số lần lặp mặc định", "Số lần lặp khởi tạo mặc định trên trang Chạy thực nghiệm.", "frontend", lo=1)
LIVE.add("beta_max", 0.2, "β tối đa trên giao diện", "Mức ngân sách hao hụt spread β lớn nhất trên thanh trượt giao diện.", "frontend", lo=0.01, hi=0.9)
LIVE.add("visual_default_theta", 100_000, "θ cho Visualize", "Mẫu R_tr dùng cho các trang Visualize (nhỏ hơn để nhanh).", "server.app", "RR-set", lo=1000)
LIVE.add("visual_max_k", 30, "k tối đa (Visualize)", "Ngân sách k tối đa khi tính trực quan hóa seed và cascade.", "server.app", lo=1)
LIVE.add("trace_max_k", 20, "k tối đa (vết CELF)", "Số bước chọn seed k tối đa khi trích xuất vết hàng đợi lười CELF.", "server.app", lo=1)
LIVE.add("rr_demo_max_k", 12, "k tối đa (RR-set demo)", "Ngân sách k tối đa dùng để chọn seed minh họa trong chế độ RR-set.", "frontend", lo=1)
LIVE.add("rr_demo_sets", 10, "Số RR-set mẫu hiển thị", "Số tập RR-set mẫu được trả về để hiển thị trực quan.", "server.app", lo=1)
LIVE.add("rr_demo_theta", 600, "θ của mẫu RR-set demo", "Kích thước mẫu θ mặc định trong chế độ minh họa cấu trúc RR-set.", "server.app", "RR-set", lo=10)
LIVE.add("rr_demo_max_theta", 5000, "θ tối đa của demo", "Kích thước mẫu θ tối đa cho phép trong chế độ minh họa RR-set.", "server.app", "RR-set", lo=10)

VIZ = _group("viz", "Visualize", affects_results=False)
VIZ.add("max_nodes", 1500, "Số nút vẽ tối đa", "Mạng lớn được lấy mẫu phân tầng theo cộng đồng.", "server.viz", lo=50)
VIZ.add("max_edges", 9000, "Số cạnh vẽ tối đa", "Số cạnh tối đa gửi về trình duyệt để vẽ đồ thị (lọc theo các nút được giữ lại).", "server.viz", lo=100)
VIZ.add("mc_runs_activation", 1500, "Mô phỏng MC cho xác suất kích hoạt", "Số mô phỏng Monte Carlo để ước lượng xác suất kích hoạt từng nút trên đồ thị trực quan.", "server.viz", lo=10)
VIZ.add("mc_runs_rr", 2000, "Mô phỏng MC trong demo RR-set", "Số mô phỏng Monte Carlo đối chiếu với ước lượng RIS phân tầng trong demo RR-set.", "server.viz", lo=10)
VIZ.add("threads", 4, "Số luồng MC (server)", "Số luồng chạy mô phỏng Monte Carlo cho các API trực quan hóa.", "server.viz", lo=1)
VIZ.add("cascade_max_steps", 60, "Số bước cascade tối đa", "Số bước lan truyền tối đa ghi nhận trong một realization cascade.", "server.viz", lo=1)

SERVER = _group("server", "Máy chủ", affects_results=False)
SERVER.add("port", 8765, "Cổng API", "Frontend proxy /api tới cổng này (VITE_API_PORT).", "server, vite.config.ts", lo=1024, hi=65535)

# ───────────────────────────────────────────────────────────────── datasets
_DATASETS = [
    # key, label, kind, min_frac, live_max_n (0 = không chạy live)
    ("netscience", "NetScience", "Đồng tác giả", 0.0, 10**9),
    ("email-eu-core", "email-Eu-core", "Email nội bộ", 0.0, 10**9),
    ("polblogs", "polblogs", "Blog chính trị", 0.0, 10**9),
    ("ca-hepph", "ca-HepPh", "Đồng tác giả", 0.0, 12_000),
    ("epinions", "Epinions", "Mạng tin cậy", 0.005, 0),
]
DATASETS: list[dict] = []
for _k, _label, _kind, _mf, _live in _DATASETS:
    _e = _k.upper().replace("-", "_")
    DATASETS.append(dict(
        key=_k, label=_label, kind=_kind,
        min_frac=float(os.environ.get(f"DASIM_DATASET_{_e}_MIN_FRAC", _mf)),
        live_max_n=int(os.environ.get(f"DASIM_DATASET_{_e}_LIVE_MAX_N", _live)),
    ))
DATASET_KEYS = [d["key"] for d in DATASETS]
DATASET_BY_KEY = {d["key"]: d for d in DATASETS}
MIN_FRAC = {d["key"]: d["min_frac"] for d in DATASETS if d["min_frac"] > 0}

# ───────────────────────────────────────────────────────────────── methods
# kind selects the implementation in src/methods.py; `stored` is the name used in results/*.csv.
METHODS = [
    dict(key="random", label="Random", stored="Random", group="Chỉ tối đa ảnh hưởng", kind="random", color="#b8bcc6", uses_rr=False),
    dict(key="degree", viz=True, label="Degree", stored="Degree", group="Chỉ tối đa ảnh hưởng", kind="degree", color="#9aa0ad", uses_rr=False),
    dict(key="pagerank", label="PageRank", stored="PageRank", group="Chỉ tối đa ảnh hưởng", kind="pagerank", color="#7c8394", uses_rr=False),
    dict(key="imm", label="IMM", stored="IMM", group="Chỉ tối đa ảnh hưởng", kind="imm", color="#6b7384", uses_rr=False, tag="RIS"),
    dict(key="celf", compare=True, viz=True, reference=True,  label="CELF-IM", stored="CELF-IM", group="Chỉ tối đa ảnh hưởng", kind="celf", color="var(--c-im)", tag="RIS"),
    dict(key="rr", compare=True, label="Comm-RoundRobin", stored="Comm-RoundRobin", group="Chiến lược theo cộng đồng", kind="roundrobin", color="var(--c-rr)", uses_rr=False),
    dict(key="quota", viz=True, label="Comm-Quota", stored="Comm-Quota", group="Chiến lược theo cộng đồng", kind="quota", color="#7a8a3a", tag="matroid"),
    dict(key="maximin", compare=True, viz=True, label="Maximin", stored="Maximin (Tsang'19)", group="Công bằng (baseline)", kind="maximin", color="var(--c-maximin)", tag="SATURATE"),
    dict(key="welfare_a", label="Welfare α = 0.5", stored="Welfare a=0.5 (Rahm.'21)", group="Công bằng (baseline)", kind="welfare", alpha_index=0, color="var(--c-welfare)"),
    dict(key="welfare_b", compare=True, label="Welfare α = −2", stored="Welfare a=-2 (Rahm.'21)", group="Công bằng (baseline)", kind="welfare", alpha_index=1, color="#0a5f61"),
    dict(key="ccdim", compare=True, viz=True, label="CC-DIM (tuyến tính)", stored="CC-DIM-linear", group="Hàm mục tiêu có λ", kind="lambda", h="linear", color="var(--c-cc)", needs_check=True, tag="Guo 2024"),
    dict(key="dasat", label="DA-sat", stored="DA-sat (ours)", group="Hàm mục tiêu có λ", kind="lambda", h="sat", color="var(--c-sat)", needs_check=True, tag="ours"),
    dict(key="dalog", compare=True, viz=True, highlight=True,  label="DA-log", stored="DA-log (ours)", group="Hàm mục tiêu có λ", kind="lambda", h="log", color="var(--c-dalog)", needs_check=True, tag="ours"),
    dict(key="dalog_b10", label="DA-log (β = β phụ)", stored="DA-log b=10% (ours)", group="Hàm mục tiêu có λ", kind="lambda", h="log", beta="alt", color="var(--c-dalog)", needs_check=True, live=False),
]
for _m in METHODS:
    _m.setdefault("uses_rr", True)
    _m.setdefault("needs_check", False)
    _m.setdefault("live", True)
    _m.setdefault("tag", "")
    _m.setdefault("viz", False)
    _m.setdefault("compare", False)
    _m.setdefault("highlight", False)
    _m.setdefault("reference", False)
METHOD_BY_KEY = {m["key"]: m for m in METHODS}
METHOD_BY_STORED = {m["stored"]: m for m in METHODS}

PRESETS = [
    dict(key="paper", label="Mẫu bài báo", dataset="email-eu-core", model="wc", k=50, methods=["celf", "ccdim", "dalog", "maximin"], reps=3, beta=5),
    dict(key="quick", label="Chạy nhanh", dataset="netscience", model="wc", k=20, methods=["celf", "ccdim", "dalog"], reps=3, beta=5),
]


# ───────────────────────────────────────────────────────────────── derived values
def theta_opt(model: str, n: int) -> int:
    """Size of the optimisation sample R_tr (also used for the check sample R_val)."""
    if model == "wc":
        return max(SAMPLING.theta_wc_min, SAMPLING.theta_wc_per_node * n)
    return SAMPLING.theta_ic


def eval_spec(model: str, theta: int, n_comm: int | None = None, live: bool = False, theta_eval: int | None = None):
    """(theta_eval, min_per_stratum) of the independent evaluation sample R_te."""
    if model == "wc":
        return (theta_eval or SAMPLING.eval_wc_mult * theta), SAMPLING.eval_wc_min_per_stratum
    if live:
        te = theta_eval or SAMPLING.live_eval_ic_theta
        return te, max(SAMPLING.eval_wc_min_per_stratum, te // (4 * max(n_comm or 1, 1)))
    return (theta_eval or SAMPLING.eval_ic_theta), SAMPLING.eval_ic_min_per_stratum


def beta_of(spec: dict, beta: float | None = None) -> float:
    """Spread budget of a lambda-method: fixed `alt` variants use beta_alt, others the given/main beta."""
    if spec.get("beta") == "alt":
        return LAMBDA.beta_alt
    return LAMBDA.beta_main if beta is None else beta


# ───────────────────────────────────────────────────────────────── public view
def public_config() -> dict:
    """Everything the UI needs: parameter documentation, datasets, methods, presets, limits."""
    groups = [g.public() for g in _GROUPS]
    return dict(
        groups=groups,
        datasets=DATASETS,
        methods=METHODS,
        presets=PRESETS,
        values={g._name: {i["field"]: i["value"] for i in g._items} for g in _GROUPS},
        fingerprint=fingerprint(),
    )


def fingerprint() -> str:
    """Short hash of every parameter that affects results, plus datasets and methods (stored with results to detect drift)."""
    blob = json.dumps(dict(v={g._name: {i["field"]: i["value"] for i in g._items if i["affects_results"]} for g in _GROUPS},
                           d=DATASETS, m=[m["key"] for m in METHODS]), sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:10]
