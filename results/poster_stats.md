# Số liệu bổ sung cho poster

Sinh bởi `experiments/poster_stats.py`; không sửa tay.

## 1. Wilcoxon cặp tại từng k: # cộng đồng được phủ, IC-0.01

Ô ghi: chênh lệch trung bình (DA-log − đối chứng) và mức ý nghĩa sau Holm (** p < 0.01; * p < 0.05; ns: không có ý nghĩa). n = 10 lần lặp; mức nhỏ nhất đạt được ≈ 0.0098.

| Dataset | k | IM thuần | Welfare α=−2 | CC-DIM (1/J) | Maximin | Chia đều |
|---|---:|---|---|---|---|---|
| email-Eu-core | 10 | +0.2 ns | +2.1 ** | +0.2 ns | +4.8 ** | +4.2 ** |
| email-Eu-core | 20 | +2.4 ** | +4.7 ** | +1.5 ** | +4.7 ** | +4.2 ** |
| email-Eu-core | 30 | +3.9 ** | +5.4 ** | +1.9 ** | +2.5 ** | +1.9 ** |
| email-Eu-core | 40 | +7.6 ** | +6.4 ** | +3.8 ** | +3.1 ** | -1.8 ** |
| email-Eu-core | 50 | +8.1 ** | +7.1 ** | +4.0 ** | +4.1 ** | +0.0 ns |
| ca-HepPh | 10 | +5.5 ** | +4.3 ** | +3.5 ** | +3.0 ** | +5.0 ** |
| ca-HepPh | 20 | +13.4 ** | +9.7 ** | +8.7 ** | +4.7 ** | +9.9 ** |
| ca-HepPh | 30 | +16.4 ** | +12.1 ** | +10.4 ** | +4.2 ** | +5.1 ** |
| ca-HepPh | 40 | +16.1 ** | +11.6 ** | +9.4 ** | +3.1 ** | -1.3 ** |
| ca-HepPh | 50 | +16.5 ** | +12.3 ** | +9.1 ** | +2.7 ** | -0.3 ns |
| Epinions | 10 | +0.6 ns | +0.6 ns | -0.2 ns | +0.6 ns | +1.6 ** |
| Epinions | 20 | +2.2 ns | +2.2 * | +0.8 ns | -1.6 ns | -2.2 ** |
| Epinions | 30 | +3.2 ** | +3.7 ** | +1.6 ** | -2.0 * | -5.0 ** |
| Epinions | 40 | +3.6 ** | +3.0 * | +1.5 * | -1.9 * | -2.2 * |
| Epinions | 50 | +3.6 ** | +1.5 ns | +1.6 ns | -1.1 ns | -1.3 ns |

## 2. Phần có seed và phần chỉ nhờ lan truyền (IC-0.01, k = 20)

Phủ = # cộng đồng có ≥ 1 thành viên kích hoạt kỳ vọng (kể cả seed). Chỉ nhờ lan truyền = phủ − # cộng đồng có seed. Spread mất so với IM thuần.

| Dataset | Phương pháp | Phủ | Có seed | Chỉ nhờ lan truyền | Spread mất |
|---|---|---:|---:|---:|---:|
| email-Eu-core | IM thuần | 23.8 | 12.0 | 11.8 | 0.0% |
| email-Eu-core | Maximin | 21.5 | 13.1 | 8.4 | 10.0% |
| email-Eu-core | Chia đều | 22.0 | 20.0 | 2.0 | 15.3% |
| email-Eu-core | DA-log | 26.2 | 14.6 | 11.6 | 3.8% |
| ca-HepPh | IM thuần | 17.5 | 7.6 | 9.9 | 0.0% |
| ca-HepPh | Maximin | 26.2 | 18.1 | 8.1 | 7.7% |
| ca-HepPh | Chia đều | 21.0 | 20.0 | 1.0 | 2.7% |
| ca-HepPh | DA-log | 30.9 | 18.7 | 12.2 | 4.7% |
| Epinions | IM thuần | 15.6 | 6.0 | 9.6 | 0.0% |
| Epinions | Maximin | 19.4 | 13.7 | 5.7 | 22.3% |
| Epinions | Chia đều | 20.0 | 20.0 | 0.0 | 21.5% |
| Epinions | DA-log | 17.8 | 9.3 | 8.5 | 3.8% |

## 3. Spread mất lớn nhất của từng phương pháp (IC-0.01, mọi dataset)

| Phương pháp | k ≥ 10 | mọi k | ở đâu (mọi k) |
|---|---:|---:|---|
| Welfare α=−2 | 12.2% | 12.2% | epinions, k = 50 |
| CC-DIM (1/J) | 4.6% | 4.6% | netscience, k = 10 |
| Maximin | 27.2% | 55.3% | polblogs, k = 1 |
| Chia đều | 26.0% | 60.9% | epinions, k = 1 |
| DA-log | 4.9% | 4.9% | ca-hepph, k = 50 |

## 4. Số cộng đồng được phủ giảm khi nới β (so sánh cùng ngân sách)

Liệt kê mọi (dataset, k) mà trung bình 10 lần lặp giảm > 0.05 cộng đồng so với β nhỏ hơn.

| Xác suất lan | Họ | Dataset | k | Giảm tối đa | Theo β = 1, 2, 5, 10, 20% |
|---|---|---|---:|---:|---|
| IC-0.01 | DA-log | email-eu-core | 20 | 1.1 | 25.9 · 25.8 · 26.2 · 25.1 · 25.1 |
| IC-0.01 | CC-DIM (1/J) | ca-hepph | 20 | 2.1 | 17.9 · 17.9 · 22.2 · 20.7 · 20.1 |
| IC-0.01 | CC-DIM (1/J) | ca-hepph | 50 | 3.8 | 21.5 · 25.6 · 27.6 · 25.4 · 23.8 |
| IC-0.01 | CC-DIM (1/J) | email-eu-core | 20 | 5.9 | 24.3 · 24.3 · 24.7 · 23.7 · 18.8 |
| IC-0.01 | CC-DIM (1/J) | email-eu-core | 50 | 4.6 | 31.6 · 32.1 · 35.0 · 35.9 · 31.3 |
| IC-0.01 | CC-DIM (1/J) | epinions | 50 | 1.5 | 24.0 · 24.3 · 25.1 · 26.0 · 24.5 |
| IC-0.01 | CC-DIM (1/J) | netscience | 20 | 10.0 | 14.0 · 14.3 · 11.6 · 5.7 · 4.3 |
| IC-0.01 | CC-DIM (1/J) | netscience | 50 | 11.5 | 18.5 · 17.8 · 11.6 · 7.0 · 7.0 |

## 5. Khi nào nên dùng DA-log: quy tắc ngưỡng

50 điểm (dataset × k × cách gán xác suất). Độ lệch = 1 − Jain(IM thuần); lợi = số cộng đồng được phủ tăng thêm.

| Ngưỡng độ lệch | # điểm trên ngưỡng | Tỷ lệ tăng ≥ 2 (trên) | Tỷ lệ tăng ≥ 2 (dưới) | Trung vị lợi (trên) |
|---:|---:|---:|---:|---:|
| 0.2 | 30 | 67% | 5% | 2.8 |
| 0.3 | 25 | 76% | 8% | 3.6 |
| 0.4 | 22 | 82% | 11% | 3.7 |
| 0.5 | 15 | 87% | 23% | 3.6 |

Spearman gộp mọi điểm: lợi ρ = +0.755, chi phí spread ρ = +0.628. Không báo p: các điểm cùng mạng không độc lập. Trong từng mạng:

- ca-hepph: ρ = +0.61 (10 điểm)
- email-eu-core: ρ = +0.24 (10 điểm)
- epinions: ρ = +0.69 (10 điểm)
- netscience: ρ = +0.75 (10 điểm)
- polblogs: lợi luôn bằng 0, không tính được ρ
