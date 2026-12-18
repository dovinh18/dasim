import { useState } from 'react'
import { ChevronDown, TriangleAlert } from 'lucide-react'
import { M, PageHead, fmt } from '../lib'
import { cv } from '../api'
import { useClaims, type Claims } from '../stats'

const hFamily = () => [
  { c: 'var(--c-dalog)', n: 'log (DA-log)', t: 'h(x)=\\dfrac{\\ln(1+x/\\varepsilon)}{\\ln(1+1/\\varepsilon)}', d: `ε = ${cv('objective', 'eps', 0.01)} · phương pháp chính` },
  { c: 'var(--c-sat)', n: 'sat', t: 'h(x)=\\min(x,\\tau)/\\tau', d: `τ = ${cv('objective', 'tau', 0.3)} · nhạy với τ` },
  { c: 'var(--c-cc)', n: 'linear', t: 'h(x)=x', d: 'CC-DIM (Guo et al., 2024)' },
  { c: 'var(--c-welfare)', n: 'power', t: 'h(x)=\\dfrac{(x+\\varepsilon)^{\\alpha}-\\varepsilon^{\\alpha}}{(1+\\varepsilon)^{\\alpha}-\\varepsilon^{\\alpha}}', d: `Welfare-α (Rahmattalabi, 2021), α ∈ {${cv<number[]>('objective', 'welfare_alphas', [0.5, -2]).join(', ')}}` },
]

const contrib = (c: Claims) => [
  ['Hàm lõm, trọng số cộng đồng đều', 'CC-DIM tuyến tính với hệ số bằng nhau suy biến thành IM thuần. Hàm lõm tạo lợi ích biên giảm dần trong mỗi cộng đồng, dồn seed sang nơi chưa được phủ.'],
  ['Chuẩn hóa λ không phụ thuộc thang đo', 'Chuẩn hóa σ/n làm thành phần spread biến mất khi lan truyền yếu (IC, p nhỏ). Chia theo σ̂_IM và D̂ giữ cho λ cùng ý nghĩa trên mọi mạng.'],
  ['RIS phân tầng — một mẫu cho mọi λ', `Gốc RR-set phân tầng đều theo cộng đồng, trọng số |C_s|/θ_s; ước lượng không chệch cho σ và σ_j, dùng lại cho cả lưới λ (nhanh hơn ${fmt(c.reuse[0], 1)}–${fmt(c.reuse[1], 1)} lần).`],
  ['Chọn λ theo ngân sách spread β', `Người dùng nói “chấp nhận mất 5% spread”; thuật toán tìm λ lớn nhất thỏa điều kiện trên mẫu kiểm tra độc lập R_val (β mặc định ${Math.round(cv('lambda', 'beta_main', 0.05) * 100)}%).`],
  ['Chứng nhận xấp xỉ hậu nghiệm', `Cận tiếp tuyến của hàm lõm + đối ngẫu LP + mẫu độc lập cho tỷ số bảo đảm riêng của từng nghiệm: ρ ≥ ${fmt(c.certMin, 3)}, trung vị ${fmt(c.certMedian, 3)} (${c.certN} chứng nhận).`],
]

const qa = (c: Claims): { q: string; s: string; a: React.ReactNode }[] => [
  { q: 'Hàm mục tiêu là gì? Miền xác định là tập nút hay tập hành động?', s: 'Hàm tập hợp trên các nút seed', a: <p><M t="F_\lambda:2^{V}\to\mathbb{R}_{+}" />, miền xác định là <b>tập các nút seed</b> <M t="S\subseteq V" /> (không phải tập hành động). Hàm là tổ hợp của spread toàn cục và độ phủ lõm theo cộng đồng.</p> },
  { q: 'Hàm có đơn điệu không?', s: 'Có', a: <p>Trong mỗi realization live-edge, tập nút đến được tăng khi thêm seed. Kỳ vọng bảo toàn tính đơn điệu; <M t="h" /> không giảm nên phép hợp thành vẫn đơn điệu.</p> },
  { q: 'Hàm có submodular không, hay chỉ giả định gần đúng?', s: 'Submodular chặt chẽ — có chứng minh', a: (<><p><M t="\sigma_{qj}" /> là kỳ vọng của hàm phủ nên submodular. Bổ đề: nếu <M t="f" /> đơn điệu submodular và <M t="h" /> lõm không giảm thì <M t="h\circ f" /> submodular. Do đó <M t="F_\lambda" /> là tổng không âm của các hàm submodular (hằng số chuẩn hóa không ảnh hưởng).</p><p><span className="tag warn">lưu ý</span>Ngưỡng cứng và Maximin <b>không</b> submodular, nên chỉ dùng làm chỉ số đánh giá hoặc xử lý bằng SATURATE.</p></>) },
  { q: 'Ràng buộc là cardinality, ngân sách, matroid hay khác?', s: 'Cardinality |S| ≤ k', a: <p>Ràng buộc số lượng <M t="|S|\le k" />. Biến thể Comm-Quota (hạn ngạch mỗi cộng đồng) là ràng buộc <b>matroid phân hoạch</b>, bảo đảm <M t="1/2" />.</p> },
  { q: 'Thuật toán có bảo đảm xấp xỉ nào? Điều kiện áp dụng?', s: `1 − 1/e với hàm chính xác; chứng nhận hậu nghiệm ≥ ${fmt(c.certMin, 3)}`, a: (<ul><li>Greedy/CELF trên hàm chính xác: <M t="1-1/e\approx0.632" /> (Nemhauser et al., 1978).</li><li>Stratified RIS: <M t="(1-1/e)\mathrm{OPT}-\varepsilon" /> với xác suất <M t="\ge1-\delta" /> khi <M t="h" /> Lipschitz — sai số cộng, không phải nhân như IMM.</li><li>Chứng nhận hậu nghiệm trên {c.certN} thí nghiệm: <M t={`\\rho\\ge${fmt(c.certMin, 3)}`} />, trung vị <M t={fmt(c.certMedian, 3)} />, độ tin cậy ≥ {Math.round((1 - cv('certificate', 'delta', 0.05)) * 100)}%.</li></ul>) },
  { q: 'Đổi lại giữa chất lượng nghiệm và thời gian tính toán?', s: `CELF ít đánh giá hơn ${fmt(c.celfEvals[0], 1)}–${fmt(c.celfEvals[1], 1)}×; RIS nhanh hơn MC tới ${fmt(c.risSpeedup[1], 0)}×`, a: (<ul><li>CELF cho cùng nghiệm với Greedy nhưng ít đánh giá lợi ích biên hơn <b>{fmt(c.celfEvals[0], 1)}–{fmt(c.celfEvals[1], 1)} lần</b>.</li><li>CELF-RIS so với Greedy-MC (runtime.csv): nhanh hơn <b>{fmt(c.risSpeedup[0], 0)}–{fmt(c.risSpeedup[1], 0)} lần</b>.</li><li>Một mẫu RIS dùng cho cả lưới λ: nhanh hơn <b>{fmt(c.reuse[0], 1)}–{fmt(c.reuse[1], 1)} lần</b>.</li></ul>) },
]

export default function Theory() {
  const [open, setOpen] = useState(2)
  const claims = useClaims()
  const QA = qa(claims), CONTRIB = contrib(claims), H_FAMILY = hFamily()
  return (
    <>
      <PageHead eyebrow="Lý thuyết" title="Mô hình, đóng góp và sáu câu hỏi" lead="Một hàm mục tiêu chung gồm ba tham số; CC-DIM, Welfare-α và IM thuần đều là trường hợp riêng." />
      <div className="formula">
        <M block t="F_\lambda(S)=(1-\lambda)\,\frac{\sigma(S)}{\hat\sigma_{\mathrm{IM}}}+\lambda\,\frac{\sum_{q}w_q\sum_{j=1}^{J_q}c_{qj}\;h\!\left(\dfrac{\sigma_{qj}(S)}{|C_{qj}|}\right)}{\hat D}" />
      </div>
      <p className="formula-cap"><M t="c_{qj}=1/J_q" /> (mỗi cộng đồng một phiếu) · <M t="\hat\sigma_{\mathrm{IM}},\hat D" /> = giá trị của greedy-IM và greedy-đa dạng ở cùng <M t="k" /></p>

      <div className="row2" style={{ marginBottom: 20 }}>
        <div className="card flat">
          <h3>Ký hiệu</h3>
          <ul className="def-list">
            <li><M t="\sigma(S)" /><span>Số nút kỳ vọng được kích hoạt trên toàn mạng khi seed là <M t="S" />.</span></li>
            <li><M t="\sigma_{qj}(S)" /><span>Số nút kỳ vọng được kích hoạt trong cộng đồng <M t="j" /> của phân hoạch <M t="q" />.</span></li>
            <li><M t="h" /><span>Hàm lõm, không giảm, <M t="h(0)=0,\ h(1)=1" />.</span></li>
            <li><M t="\lambda" /><span>Hệ số đánh đổi, <M t="\lambda\in[0,1]" />; <M t="\lambda=0" /> ⇒ IM thuần.</span></li>
            <li><M t="\beta" /><span>Ngân sách spread: chọn <M t="\lambda" /> lớn nhất sao cho spread ≥ <M t="(1-\beta)" /> spread của greedy-IM.</span></li>
          </ul>
        </div>
        <div className="card flat">
          <h3>Họ hàm lõm h</h3>
          <div className="hfam">
            {H_FAMILY.map((h) => (
              <div className="hrow" key={h.n}>
                <span className="nm"><i className="dot" style={{ background: h.c }} />{h.n}</span>
                <span className="ds"><M t={h.t} /> <span style={{ color: 'var(--ink-3)', fontSize: 12.5 }}>· {h.d}</span></span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <h2 style={{ font: '600 20px var(--serif)', margin: '34px 0 14px' }}>Năm đóng góp</h2>
      <div className="contrib">
        {CONTRIB.map(([t, d]) => (<div key={t}><div><h3>{t}</h3><p>{d}</p></div></div>))}
      </div>
      <div className="callout warn" style={{ marginTop: 20 }}>
        <TriangleAlert size={20} />
        <p><b>Định vị trung thực.</b> Dùng hàm lõm cho độ phủ nhóm đã có trong Rahmattalabi et al. (AAAI 2021), nên đó không phải điểm mới. Phần đóng góp nằm ở trọng số cộng đồng đều, λ không phụ thuộc thang đo, tái sử dụng mẫu RIS phân tầng, chọn λ theo β, chứng nhận hậu nghiệm, và phân tích điểm suy biến của CC-DIM.</p>
      </div>

      <h2 style={{ font: '600 20px var(--serif)', margin: '34px 0 14px' }}>Sáu câu hỏi của đề bài</h2>
      <div className="qa">
        {QA.map((x, i) => (
          <div className="qa-item" key={i} data-open={open === i}>
            <button className="qa-q" aria-expanded={open === i} aria-controls={`qa-${i}`} onClick={() => setOpen(open === i ? -1 : i)}>
              <span className="qa-n">Q{i + 1}</span>
              <span className="qa-t">{x.q}<small>{x.s}</small></span>
              <ChevronDown className="qa-chev" size={18} />
            </button>
            <div className="qa-a" id={`qa-${i}`} role="region"><div><div className="qa-body">{x.a}</div></div></div>
          </div>
        ))}
      </div>
    </>
  )
}
