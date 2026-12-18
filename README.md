# DASIM: Diversity-Aware Submodular Influence Maximization

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Topic: SNA](https://img.shields.io/badge/Topic-SNA%20Final%20Project-orange.svg)](#)

> **Final Project — Môn Phân tích mạng xã hội (Social Network Analysis - SNA) · Đề tài 16**  
> **Câu hỏi nghiên cứu:** Làm thế nào lựa chọn $k$ nút seed vừa tạo ra phạm vi lan truyền lớn, vừa tiếp cận được nhiều cộng đồng người dùng khác nhau?

---

## 📌 Mục lục
- [Ý tưởng chính & Mô hình toán](#-ý-tưởng-chính--mô-hình-toán)
- [Điểm cải tiến cốt lõi](#-điểm-cải-tiến-cốt-lõi)
- [Trả lời 6 câu hỏi lý thuyết](#-trả-lời-6-câu-hỏi-lý-thuyết)
- [Dữ liệu thực nghiệm](#-dữ-liệu-thực-nghiệm)
- [Kết quả thực nghiệm nổi bật](#-kết-quả-thực-nghiệm-nổi-bật)
- [Cấu trúc mã nguồn](#-cấu-trúc-mã-nguồn)
- [Hướng dẫn cài đặt & Chạy lại](#-hướng-dẫn-cài-đặt--chạy-lại)
- [Tài liệu liên quan](#-tài-liệu-liên-quan)

---

## 💡 Ý tưởng chính & Mô hình toán

Lan truyền theo mô hình **Independent Cascade (IC)** (Kempe et al., 2003) trên đồ thị có hướng $G = (V, E)$: khi $u$ vừa được kích hoạt, $u$ có đúng một lần thử kích hoạt mỗi hàng xóm ra $v$, thành công với xác suất $p_{uv}$. Dự án xét **hai cách gán $p_{uv}$ trong cùng mô hình IC**, không phải hai mô hình khác nhau:

- **IC-0.01**: xác suất đều $p_{uv} = 0.01$ cho mọi cạnh (tin lan yếu).
- **IC-WC** (weighted cascade): $p_{uv} = 1/\text{indeg}(v)$, như Kempe et al. (2003) và CC-DIM (tin lan mạnh).

Mô hình đồng cấp với IC là Linear Threshold (LT); dự án chưa xét LT.

Hàm mục tiêu tổng quát (miền xác định: tập nút $S \subseteq V$, ràng buộc $|S| \le k$):

$$F_\lambda(S) = (1-\lambda) \cdot \frac{\sigma(S)}{\hat\sigma_{\text{IM}}} + \lambda \cdot \frac{\sum_{q} w_q \sum_{j=1}^{J_q} c_{qj} \cdot h\left(\frac{\sigma_{qj}(S)}{|C_{qj}|}\right)}{\hat D}$$

*   $\sigma(S)$: Số nút kỳ vọng được kích hoạt trên toàn mạng.
*   $\sigma_{qj}(S)$: Số nút kỳ vọng được kích hoạt trong cộng đồng $j$ của phân hoạch $q$.
*   $h(x)$: Hàm lõm, không giảm thỏa mãn $h(0) = 0, h(1) = 1$:
    *   **`log` (Phương pháp đề xuất chính DA-log):** $h(x) = \frac{\log(1 + x/\varepsilon)}{\log(1 + 1/\varepsilon)}$ với $\varepsilon = 0.01$.
    *   `sat`: $h(x) = \min(x, \tau)/\tau$ với $\tau = 0.3$.
    *   `linear`: $h(x) = x$ (tương ứng CC-DIM, Guo et al., 2024).
    *   `power`: $u^\alpha/\alpha$ (tương ứng Welfare-alpha, Rahmattalabi et al., 2021).
*   $c_{qj} = 1/J_q$: **Mỗi cộng đồng có trọng số ngang nhau**, đúng với bản chất câu hỏi nghiên cứu "tiếp cận nhiều cộng đồng".
*   $\hat\sigma_{\text{IM}}, \hat D$: Spread của greedy-IM và độ đa dạng của greedy-đa dạng ở cùng ngân sách $k$. Đây là **chuẩn hóa không phụ thuộc thang đo (scale-free)** giúp $\lambda$ có cùng ý nghĩa trên mọi mạng.

---

## 🚀 Điểm cải tiến cốt lõi

1.  **Hàm lõm trọng số đều thay cho hàm tuyến tính (CC-DIM):**
    *   CC-DIM tuyến tính với trọng số bằng nhau sẽ suy biến trùng hoàn toàn với IM thuần.
    *   Hàm lõm tạo hiệu ứng **lợi ích biên giảm dần** trong từng cộng đồng, buộc thuật toán tự động phân bổ seed sang các cộng đồng chưa được tiếp cận.
2.  **Chuẩn hóa $\lambda$ không phụ thuộc thang đo (Scale-free Normalization):**
    *   Chuẩn hóa cũ $\sigma/n$ khiến thành phần spread gần như biến mất khi lan truyền yếu (ví dụ $p=0.01$). Chuẩn hóa mới đảm bảo $\lambda$ giữ nguyên tỷ lệ đánh đổi trên mọi quy mô mạng.
3.  **Lấy mẫu phân tầng Stratified RIS (1 mẫu cho mọi $\lambda$):**
    *   Gốc RR-set được phân tầng đều theo cộng đồng, mỗi tập mang trọng số $|C_s|/\theta_s$.
    *   Ước lượng không chệch cho $\sigma$ và $\sigma_j$ trên mọi phân hoạch, tái sử dụng toàn bộ mẫu cho mọi $\lambda$ (tăng tốc 3.6–9.2 lần).
4.  **Lựa chọn $\lambda$ thích nghi theo ngân sách spread $\beta$ (Mặc định 5%):**
    *   Người dùng chỉ cần đưa ra mức hy sinh spread chấp nhận được (ví dụ $\le 5\%$), thuật toán tự động tìm $\lambda$ tối ưu trên lưới mà không cần mò mẫm tham số.
5.  **Chứng nhận xấp xỉ hậu nghiệm (Posterior Approximation Certificate):**
    *   Kết hợp cận tiếp tuyến của hàm lõm + cận đối ngẫu LP cho hàm phủ + mẫu đánh giá độc lập để đưa ra tỷ số bảo đảm lý thuyết cho từng nghiệm thực tế: $F(S) \ge \rho \cdot \text{OPT}$ với $\rho \ge 0.785$ (trung vị $0.943$) với độ tin cậy $\ge 95\%$.

---

## 📖 Trả lời 6 câu hỏi lý thuyết

| # | Câu hỏi | Lời giải đáp trong đề tài |
|---|---|---|
| **1** | Hàm mục tiêu & Miền xác định | $F_\lambda : 2^V \to \mathbb{R}_+$, miền xác định là tập các nút seed $S \subseteq V$. |
| **2** | Tính đơn điệu? | **Có.** Trong mọi realization live-edge, tập nút đến được tăng dần theo $S$; kỳ vọng tuyến tính và hàm $h$ không giảm giữ nguyên tính đơn điệu. |
| **3** | Submodular hay giả định gần đúng? | **Submodular chặt chẽ (đã chứng minh).** $\sigma_{qj}$ là kỳ vọng hàm phủ $\implies$ submodular. Bổ đề: nếu $f$ đơn điệu submodular và $h$ lõm không giảm thì $h \circ f$ submodular. Các chỉ số như ngưỡng cứng và Maximin **không submodular** nên chỉ dùng đánh giá. |
| **4** | Ràng buộc bài toán | Ràng buộc số lượng (cardinality) $|S| \le k$. Chiến lược hạn ngạch cộng đồng (`Comm-Quota`) tương ứng ràng buộc **Matroid phân hoạch**. |
| **5** | Bảo đảm xấp xỉ | • Greedy/CELF hàm chính xác: $1 - 1/e \approx 0.632$ (Nemhauser 1978).<br>• Với Stratified RIS: đạt $(1 - 1/e)\text{OPT} - \varepsilon$ với xác suất $\ge 1 - \delta$ khi $h$ thỏa Lipschitz.<br>• Chứng nhận hậu nghiệm thực tế: $\rho \ge 0.785$, trung vị $0.943$ trên 300 thực nghiệm.<br>• Matroid phân hoạch: bảo đảm $1/2$. |
| **6** | Đánh đổi Chất lượng vs Thời gian | CELF cho cùng nghiệm chính xác như Greedy nhưng giảm số lần tính lợi ích biên từ 5–15 lần. Stratified RIS giảm thời gian từ $O(k n R m)$ xuống $O(k(n+m)\log n / \varepsilon^2)$, nhanh hơn Monte Carlo 380–410 lần. |

---

## 📊 Dữ liệu thực nghiệm

Toàn bộ dữ liệu được tải từ các nguồn uy tín ([SNAP Stanford](https://snap.stanford.edu/data/) và [Newman Lab](http://www-personal.umich.edu/~mejn/netdata/)):

| Dataset | Loại đồ thị | $n$ (Largest WCC) | $m$ (Cạnh có hướng) | Cộng đồng | Nguồn tham chiếu |
|---|---|---:|---:|---|---|
| **NetScience** | Đồng tác giả | 379 | 1,828 | Louvain (19) | Newman (2006) |
| **email-Eu-core** | Email nội bộ | 986 | 24,929 | **Thực tế: 42 phòng ban** | SNAP; Yin et al. (2017) |
| **polblogs** | Blog chính trị | 1,222 | 19,021 | **Thực tế: 2 phe phái** | Adamic & Glance (2005) |
| **ca-HepPh** | Trích dẫn / Đồng tác giả | 11,204 | 235,238 | Louvain (37) | SNAP; Leskovec et al. (2007) |
| **Epinions** | Mạng tin cậy người dùng | 75,877 | 508,836 | Louvain gộp nhóm nhỏ (28) | SNAP; Richardson et al. (2003) |

---

## 🏆 Kết quả thực nghiệm nổi bật

### 1. Số cộng đồng tiếp cận được ($k = 50$, trung bình 10 lần chạy độc lập)
*Tại ngân sách spread $\beta = 5\%$ (chấp nhận mất tối đa 5% tổng tầm ảnh hưởng so với CELF-IM)*:

| Thiết lập | Dataset (Số CĐ) | Phương pháp | Spread mất (%) | Số CĐ tiếp cận ($\ge 1$ nút) | Lan truyền tới (ko tính seed) |
|:---:|---|---|---:|---:|---:|
| **IC-0.01** | **email-Eu-core** (42) | CELF-IM | 0.0% | 30.9 | 24.7 |
| | | Welfare ($\alpha = -2$) | 4.7% | 31.9 | 23.0 |
| | | CC-DIM-linear | 4.0% | 35.0 | 23.4 |
| | | Maximin | 7.4% | 34.9 | 22.6 |
| | | **DA-log (Đề xuất)** | **4.5%** | **39.0** | **23.4** |
| **IC-0.01** | **ca-HepPh** (37) | CELF-IM | 0.0% | 20.2 | 18.8 |
| | | Welfare ($\alpha = -2$) | 8.5% | 24.4 | 18.1 |
| | | CC-DIM-linear | 4.6% | 27.6 | 17.8 |
| | | Maximin | 8.7% | 34.0 | 17.9 |
| | | **DA-log (Đề xuất)** | **4.9%** | **36.7** | **20.0** |
| **IC-0.01** | **Epinions** (28) | CELF-IM | 0.0% | 23.1 | 22.8 |
| | | CC-DIM-linear | 2.9% | 25.1 | 22.9 |
| | | **DA-log (Đề xuất)** | **4.0%** | **26.7** | **22.9** |
| | | DA-log ($\beta = 10\%$) | 9.5% | **28.0** | 22.4 |

> [!NOTE]
> Kiểm định **Wilcoxon signed-rank** (hiệu chỉnh Holm-Bonferroni, $p < 0.001$): DA-log vượt trội hơn tất cả 10 phương pháp baseline trên email-Eu-core (+2 đến +9 cộng đồng) và ca-HepPh (+4 đến +20 cộng đồng).

### 2. Trực quan hóa đường cong đánh đổi Pareto
Phương pháp **DA-log** (đường màu đỏ/đậm) thống trị đường biên Pareto giữa tổng Spread và Độ đa dạng tiếp cận cộng đồng so với CC-DIM và Welfare:

<p align="center">
  <img src="results/figures/pareto_ic_k50.png" width="85%" alt="Đường cong Pareto, IC-0.01, k=50" />
</p>

### 3. Phân tích tính trung thực học thuật (Negative Results)
*   **Khi nào đa dạng hóa có lợi?** Tương quan Spearman $r_s = +0.75$: Đa dạng hóa chỉ mang lại lợi ích lớn khi giải pháp IM thuần vốn dĩ bị phân phối lệch mạng. Nếu mạng đã cân bằng sẵn (như `polblogs`), lợi ích thu được không đáng kể.
*   **Cộng đồng thuật toán (Louvain) vs Nhóm mục tiêu thực tế:** Tối ưu hóa theo Louvain không tự động mang lại sự công bằng trên các nhóm thuộc tính thật (chỉ đạt độ phủ phòng ban 0.22 so với 0.38 khi dùng nhãn thật).

---

## 📁 Cấu trúc mã nguồn

```bash
Project/
├── data/
│   ├── raw/                   # Dữ liệu gốc tải về
│   ├── processed/             # Đồ thị CSR nén (.npz) & nhãn cộng đồng (.npy)
│   └── download.sh            # Script tự động tải 5 bộ dữ liệu
├── src/
│   ├── graphs.py              # Xử lý đồ thị, Louvain, gộp cộng đồng nhỏ
│   ├── sampling.py            # Numba JIT kernels: sinh RR-set & mô phỏng Monte Carlo
│   ├── ris.py                 # Stratified RIS (RRCollection)
│   ├── objective.py           # Hàm mục tiêu F_λ & các dạng hàm lõm h(x)
│   ├── algorithms.py          # CELF, Greedy, IMM, SATURATE, Heuristics
│   ├── metrics.py             # Tính Spread, độ phủ min/p10, Jain, Overlap
│   └── certify.py             # Chứng nhận xấp xỉ hậu nghiệm (Theorem 3, LP dual)
├── experiments/               # Toàn bộ script thí nghiệm chuyên biệt
│   ├── exp_main.py            # Thí nghiệm chính so sánh các thuật toán
│   ├── exp_budget.py          # Thí nghiệm với các mức ngân sách beta
│   ├── exp_certificate.py     # Thí nghiệm đo tỷ số chứng nhận hậu nghiệm
│   ├── run_queue.py           # Quản lý hàng đợi tiến trình đa nhiệm
│   ├── analysis.py            # Tính CI 95%, Wilcoxon test, Spearman correlation
│   └── make_figures.py        # Xuất 16 biểu đồ khoa học
├── results/
│   ├── figures/               # 16 đồ thị biểu diễn kết quả (.png)
│   ├── stats.md               # Toàn bộ bảng số liệu thống kê chi tiết
│   └── *.csv                  # Dữ liệu log thô của từng vòng chạy
├── requirements.txt           # Thư viện phụ thuộc (Python 3.10+, Numba, Scipy,...)
└── run_all.sh                 # Script chạy toàn bộ thực nghiệm (1-click)
```

---

## 🛠 Hướng dẫn cài đặt & Chạy lại

### 1. Cài đặt môi trường
Yêu cầu Python 3.10 trở lên:
```bash
pip install -r requirements.txt
```

### 2. Tải dữ liệu
Tự động tải và giải nén 5 bộ dữ liệu vào `data/raw/`:
```bash
sh data/download.sh
```

### 3. Tái lập toàn bộ kết quả (One-click Reproduction)
Chạy toàn bộ pipeline (ước tính ~68 phút trên máy đa nhân):
```bash
sh run_all.sh
```
Kết quả thống kê sẽ được cập nhật tự động vào `results/stats.md` và hình vẽ xuất ra tại `results/figures/`.

---


### 4. Giao diện web (dashboard + chạy thực nghiệm trực tiếp)
Hai tiến trình: backend Python (dùng đúng mã `src/`) và frontend React.
```bash
python -m uvicorn server.app:app --port 8765      # backend, tại thư mục dự án
npm --prefix frontend install && npm --prefix frontend run dev   # frontend, mở http://localhost:5173
```
Trang: Tổng quan · Lý thuyết · Dữ liệu · Tham số · Chạy thực nghiệm · Visualize (mạng thật + seed, lan truyền từng bước, CELF từng bước, RR-set) · Bảng kết quả · Phân tích. Các bảng/biểu đồ đọc trực tiếp `results/*.csv`; khi backend tắt chỉ mất phần chạy live và visualize. Chạy live hỗ trợ NetScience, email-Eu-core, polblogs, ca-HepPh (Epinions chỉ xem kết quả lưu sẵn); server giới hạn 2 job đồng thời, ưu tiên thấp, để không làm nghẽn máy.

### 5. Cấu hình tập trung (`src/config.py`)
Mọi tham số (mô hình khuếch tán, mẫu RIS, hàm mục tiêu, lưới λ/β, thuật toán, thiết kế thí nghiệm, giới hạn chạy live, Visualize, danh sách mạng và phương pháp) chỉ được định nghĩa ở `src/config.py`; `src/`, `experiments/common.py`, `server/` và giao diện đều đọc từ đó. Backend phát hành qua `GET /api/config`, trang **Tham số** dựng từ chính dữ liệu này. Ghi đè bằng biến môi trường `DASIM_<NHÓM>_<TÊN>` (khởi động lại server để có hiệu lực), ví dụ:
```bash
DASIM_DIFFUSION_P_IC=0.02 DASIM_LIVE_MAX_K=30 python -m uvicorn server.app:app --port 8765
```
Mỗi lần chạy `experiments/exp_main.py` ghi `results/config_snapshot.json`; trang Tham số cảnh báo nếu cấu hình hiện hành khác cấu hình đã tạo ra `results/*.csv`. Kiểm tra: `python -m pytest tests/test_config.py`.

---

## 📚 Tài liệu liên quan
*   [stats.md](results/stats.md): Bảng số liệu chi tiết kèm khoảng tin cậy 95% và giá trị kiểm định $p$-value.
*   [Tong_hop_5_bai_bao_DASIM.pdf](../Documents/Tong_hop_5_bai_bao_DASIM.pdf): Tổng hợp 5 bài báo khoa học nền tảng về đề tài.
