import { BookOpen, Database, FlaskConical, Network, Table2, LineChart, SlidersHorizontal } from 'lucide-react'
import { M, PageHead, fmt, modelTag } from '../lib'
import { useMainAgg, useClaims, DS_LABEL, DS_ORDER } from '../stats'
import { cv } from '../api'
import type { PageProps } from '../App'

const TILES = [
  ['ly-thuyet', BookOpen, 'Lý thuyết', 'Hàm mục tiêu, tính đơn điệu/submodular, ràng buộc, bảo đảm xấp xỉ, đánh đổi chất lượng – thời gian.'],
  ['du-lieu', Database, 'Dữ liệu', 'Các mạng từ SNAP/Newman, phân phối bậc, kích thước cộng đồng, tiền xử lý.'],
  ['tham-so', SlidersHorizontal, 'Tham số', 'Toàn bộ tham số tính toán: θ, ε, τ, α, β, λ, k, số lần lặp, chứng nhận.'],
  ['thuc-nghiem', FlaskConical, 'Chạy thực nghiệm', 'Chọn mạng, mô hình, thuật toán, tham số rồi chạy thật bằng mã Python của đề tài.'],
  ['visualize', Network, 'Visualize', 'Mạng thật + seed, cascade từng bước, quá trình CELF, cấu trúc RR-set.'],
  ['ket-qua', Table2, 'Bảng kết quả', 'Toàn bộ phương pháp × mạng × ngân sách k, trung bình ± CI 95% trên các lần lặp.'],
  ['phan-tich', LineChart, 'Phân tích', 'Pareto, ngân sách β, độ nhạy, chứng nhận, thời gian, robustness, khi nào có lợi.'],
] as const

function Headline({ model, k }: { model: 'ic' | 'wc'; k: number }) {
  const { agg, loading } = useMainAgg(model)
  return (
    <div className="card">
      <h2>Số cộng đồng chạm tới — {modelTag(model)} (k = {k})</h2>
      <p className="sub">Trung bình {cv('experiment', 'repeats', 10)} lần lặp; “mất” là % spread so với CELF-IM. Dữ liệu đọc trực tiếp từ <code>results/main_{model}.csv</code>.</p>
      {loading || !agg ? <p className="dim">Đang tải…</p> : (
        <div className="table-wrap"><table className="t sm">
          <thead><tr><th className="l">Dữ liệu</th><th>CELF-IM</th><th>CC-DIM</th><th>DA-log</th><th>Mất (DA-log)</th><th>Maximin</th><th>Mất (Maximin)</th></tr></thead>
          <tbody>
            {DS_ORDER.filter((d) => agg[d]).map((d) => {
              const g = (m: string, c: string) => agg[d][m]?.[k]?.[c]?.mean
              const vals = ['CELF-IM', 'CC-DIM-linear', 'DA-log (ours)', "Maximin (Tsang'19)"].map((m) => g(m, 'reached_any') ?? NaN)
              return (
                <tr key={d}>
                  <td className="l">{DS_LABEL[d]}</td>
                  {vals.slice(0, 3).map((v, i) => <td key={i} className={i === 2 ? 'hi' : ''}>{fmt(v, 1)}</td>)}
                  <td>{fmt(g('DA-log (ours)', 'loss') ?? NaN, 1)}%</td>
                  <td>{fmt(vals[3], 1)}</td>
                  <td>{fmt(g("Maximin (Tsang'19)", 'loss') ?? NaN, 1)}%</td>
                </tr>
              )
            })}
          </tbody>
        </table></div>
      )}
    </div>
  )
}

export default function Overview({ go, cfg }: PageProps) {
  const claims = useClaims()
  const kmax = Math.max(...(cv<number[]>('experiment', 'k_list', [50])))
  const nLambda = cfg?.methods.filter((m) => m.kind === 'lambda').length ?? 0
  return (
    <>
      <PageHead
        eyebrow="SNA Final Project · Đề tài 16"
        title="Tối đa hóa ảnh hưởng có xét tính đa dạng cộng đồng"
        lead={<>Chọn <M t="k" /> nút seed để thông tin vừa lan rộng, vừa chạm tới nhiều cộng đồng. DA-log thay hàm tuyến tính của CC-DIM bằng hàm lõm, dùng RIS phân tầng và chọn <M t="\lambda" /> theo ngân sách spread <M t="\beta" />.</>}
      />
      <div className="kpis">
        <div className="stat"><div className="v">{cfg?.datasets.length ?? '…'}<small>mạng</small></div><div className="l">{cfg?.datasets.map((d) => d.label).join(', ')}</div></div>
        <div className="stat"><div className="v">{cfg?.methods.length ?? '…'}<small>phương pháp</small></div><div className="l">Trong đó {nLambda} dùng λ (CC-DIM, DA-sat, DA-log); còn lại là baseline và chiến lược cộng đồng</div></div>
        <div className="stat"><div className="v">{cv('experiment', 'repeats', '…')}<small>lần lặp</small></div><div className="l">Mỗi lần dùng một mẫu RR khác; CI 95%, k ∈ {'{'}{cv<number[]>('experiment', 'k_list', []).join(', ')}{'}'}</div></div>
        <div className="stat"><div className="v">{claims.ready ? `≥ ${fmt(claims.certMin, 3)}` : '…'}</div><div className="l">Chứng nhận hậu nghiệm F(S) ≥ ρ·OPT, nhỏ nhất trong {claims.certN} chứng nhận (tin cậy ≥ {Math.round((1 - cv('certificate', 'delta', 0.05)) * 100)}%)</div></div>
        <div className="stat"><div className="v">{claims.ready ? `~${fmt(Math.round(Math.max(...claims.risSpeedup)), 0)}` : '…'}<small>×</small></div><div className="l">CELF-RIS nhanh hơn Greedy-MC (cao nhất trong runtime.csv)</div></div>
      </div>
      <div className="row2" style={{ marginBottom: 20 }}>
        <Headline model="ic" k={kmax} />
        <Headline model="wc" k={kmax} />
      </div>
      <div className="row4">
        {TILES.map(([id, Icon, t, d]) => (
          <a key={id} className="tile" href={`#/${id}`} onClick={() => go(id)}><Icon size={22} /><h3>{t}</h3><p>{d}</p></a>
        ))}
      </div>
    </>
  )
}
