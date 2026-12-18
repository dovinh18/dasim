import { useState } from 'react'
import { useGet } from '../api'
import { PageHead, fmt } from '../lib'
import { BarChart } from '../charts/Base'
import type { PageProps } from '../App'

interface AttrInfo { name: string; scope: string; sample: string; used: boolean; desc: string }
interface Ds {
  label: string
  name: string; n: number; m: number; directed: boolean; J: number; sizes: number[]; truth: boolean; nmi_louvain_truth: number | null
  citation: string; min_frac: number; avg_out_deg: number; max_out_deg: number; max_in_deg: number; deg_hist: number[]; live: boolean; theta_wc: number; theta_ic: number
  schema?: { format: string; files: string[]; attrs: AttrInfo[]; node_unit?: string; comm_unit?: string }
}

const cap = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s)
function unitsOf(d: Ds, kind?: string): [string, string] {
  if (d.schema?.node_unit && d.schema?.comm_unit) return [d.schema.node_unit, d.schema.comm_unit]
  const k = (kind ?? '').toLowerCase()
  if (k.includes('email')) return ['nhân viên', 'phòng ban']
  if (k.includes('blog')) return ['blog', 'phe chính trị']
  if (k.includes('tác giả')) return ['tác giả', d.name === 'netscience' ? 'nhóm nghiên cứu' : 'cộng đồng']
  if (k.includes('tin cậy')) return ['người dùng', 'cộng đồng']
  return ['nút', 'cộng đồng']
}

const steps = (pIc: number, minFracs: string) => [
  ['Tải', 'File gốc từ SNAP (Stanford) hoặc trang dữ liệu của M. Newman, lưu trong data/raw.'],
  ['Thành phần liên thông', 'Giữ thành phần liên thông yếu lớn nhất, đánh số lại 0…n−1, bỏ self-loop.'],
  ['Vô hướng → có hướng', 'Cạnh vô hướng thay bằng hai cạnh có hướng (NetScience, ca-HepPh).'],
  ['Xác suất cạnh', `Mô hình Independent Cascade, hai cách gán: IC-WC p(u→v) = 1/indeg(v); IC-${pIc} p đồng nhất.`],
  ['Cộng đồng', 'Nhãn thật nếu có (email-Eu-core: 42 phòng ban; polblogs: 2 phe). Còn lại Louvain γ = 1 trên đồ thị vô hướng.'],
  ['Gộp nhóm nhỏ', `${minFracs}: cộng đồng Louvain nhỏ hơn ngưỡng được hòa vào cộng đồng láng giềng nhiều nhất (không tạo nhóm “khác”).`],
]

export default function Data({ backend, cfg }: PageProps) {
  const { data, error } = useGet<Ds[]>(backend === 'up' ? '/datasets?schema=1' : null)
  const [sel, setSel] = useState(cfg?.presets[0]?.dataset ?? 'email-eu-core')
  const d = data?.find((x) => x.name === sel)
  return (
    <>
      <PageHead eyebrow="Dữ liệu" title={`${cfg?.datasets.length ?? ""} mạng từ nguồn học thuật được công nhận`} lead="Đề bài yêu cầu dữ liệu từ nguồn uy tín: toàn bộ lấy từ SNAP Stanford và trang dữ liệu mạng của Newman." />

      <div className="table-wrap" style={{ marginBottom: 20 }}>
        <table className="t">
          <thead><tr><th className="l">Mạng</th><th className="l">Loại</th><th>Số nút (n)</th><th>Số cạnh có hướng (m)</th><th>Số cộng đồng (J)</th><th>Độ phân hoạch</th><th>⟨deg⟩</th><th>max out / in</th><th className="l col-cite">Nguồn</th></tr></thead>
          <tbody>
            {(data ?? []).map((x) => (
              <tr key={x.name} className={sel === x.name ? 'hl' : ''} onClick={() => setSel(x.name)} style={{ cursor: 'pointer' }}>
                <td className="l">{x.label}</td><td className="l">{cfg?.datasets.find((d) => d.key === x.name)?.kind}</td>
                <td>{x.n.toLocaleString()}</td><td>{x.m.toLocaleString()}</td><td>{x.J}</td><td>{x.truth ? 'nhãn thật' : 'Louvain'}</td>
                <td>{fmt(x.avg_out_deg, 1)}</td><td>{x.max_out_deg} / {x.max_in_deg}</td>
                <td className="l dim col-cite">{x.citation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {backend !== 'up' && <div className="banner">Backend tắt: bật backend để xem thống kê mạng.</div>}
      {error && <div className="banner">Lỗi: {error}</div>}

      {d && (() => {
        const maxC = d.sizes[0] ?? 0
        const minC = d.sizes[d.sizes.length - 1] ?? 0
        const medC = d.sizes[Math.floor(d.sizes.length / 2)] ?? 0
        const ratio = minC > 0 ? maxC / minC : maxC
        const zeroOut = d.deg_hist[0] ?? 0
        const peakBin = d.deg_hist.reduce((best, v, i, arr) => (v > arr[best] ? i : best), 0)
        const [nodeUnit, commUnit] = unitsOf(d, cfg?.datasets.find((x) => x.key === d.name)?.kind)
        const binLabel = (i: number) => (i === 0 ? '0 kết nối' : `${2 ** i - 1}–${2 ** (i + 1) - 2} kết nối`)
        return (
          <div className="row2" style={{ marginBottom: 20 }}>
            <BarChart
              title={`Quy mô từng ${commUnit} — ${d.label}`}
              sub={`Mỗi thanh là số ${nodeUnit} thuộc một ${commUnit}${d.J > 24 ? ` (đang hiện 24/${d.J} nhóm đông nhất)` : ` (${d.J} nhóm)`} · ${d.truth ? 'nhãn thật' : 'Louvain'}`}
              bars={d.sizes.slice(0, 24).map((v, i) => ({
                label: `${cap(commUnit)} ${i + 1}`,
                value: v,
                color: 'var(--c-dalog)',
              }))}
              xLabel={`Số ${nodeUnit} trong ${commUnit}`} xFmt={(v) => fmt(v, 0)}
              footer={
                <div style={{ marginTop: 14 }}>
                  <div className="kpis kpis-3" style={{ marginBottom: 10 }}>
                    <div className="stat"><div className="v">{maxC.toLocaleString()}</div><div className="l">{cap(commUnit)} lớn nhất ({nodeUnit})</div></div>
                    <div className="stat"><div className="v">{minC.toLocaleString()}</div><div className="l">{cap(commUnit)} nhỏ nhất ({nodeUnit})</div></div>
                    <div className="stat"><div className="v">{fmt(ratio, ratio < 10 ? 1 : 0)}:1</div><div className="l">Chênh lệch lớn/nhỏ (trung vị {medC})</div></div>
                  </div>
                  <p className="note" style={{ margin: 0 }}>
                    {d.J > 24 && <>Còn <b>{d.J - 24} {commUnit} nhỏ</b> ({d.sizes[24]}–{minC} {nodeUnit}) chưa vẽ. </>}
                    {ratio >= 3
                      ? `Quy mô các ${commUnit} chênh lệch lớn nên IM thuần dễ dồn seed vào vài nhóm đầu bảng và bỏ sót các nhóm nhỏ.`
                      : `Các ${commUnit} có quy mô gần bằng nhau nên IM thuần ít bị lệch.`}
                  </p>
                </div>
              }
            />
            <BarChart
              title={`Số kết nối đi ra của mỗi ${nodeUnit} — ${d.label}`}
              sub={`Ví dụ: có ${d.deg_hist[peakBin].toLocaleString()} ${nodeUnit} nối trực tiếp tới ${binLabel(peakBin)} (nhóm đông nhất)`}
              bars={d.deg_hist.map((v, i) => ({
                label: binLabel(i),
                value: v,
                color: 'var(--c-welfare)',
              })).filter((b) => b.value > 0)}
              xLabel={`Số lượng ${nodeUnit}`} xFmt={(v) => fmt(v, 0)}
              footer={
                <div style={{ marginTop: 14 }}>
                  <div className="kpis kpis-3" style={{ marginBottom: 10 }}>
                    <div className="stat"><div className="v">{fmt(d.avg_out_deg, 1)}</div><div className="l">Trung bình kết nối ra / {nodeUnit}</div></div>
                    <div className="stat"><div className="v">{d.max_out_deg.toLocaleString()}</div><div className="l">{cap(nodeUnit)} kết nối nhiều nhất (hub)</div></div>
                    {zeroOut > 0
                      ? <div className="stat"><div className="v">{zeroOut.toLocaleString()}</div><div className="l">{cap(nodeUnit)} có 0 kết nối ra (không lan tiếp)</div></div>
                      : <div className="stat"><div className="v">{d.deg_hist[peakBin].toLocaleString()}</div><div className="l">{cap(nodeUnit)} ở mức phổ biến ({binLabel(peakBin)})</div></div>}
                  </div>
                  <p className="note" style={{ margin: 0 }}>
                    Rất ít {nodeUnit} ở cuối bảng có lượng kết nối cực lớn (hub) nhưng lại chi phối lan truyền — IM thuần thường chọn dồn vào các hub này.
                  </p>
                </div>
              }
            />
          </div>
        )
      })()}

      {d?.schema && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="card-h">
            <div>
              <h2>Thuộc tính trong bộ dữ liệu — {d.label}</h2>
              <p className="sub" style={{ margin: 0 }}>
                Định dạng: <b>{d.schema.format}</b> · Tệp gốc: {d.schema.files.map((f, i) => <span key={f}>{i > 0 && ' + '}<code>data/raw/{f}</code></span>)}
              </p>
            </div>
            <span className="badge">{d.schema.attrs.length} thuộc tính</span>
          </div>
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="t sm params-t">
              <thead>
                <tr>
                  <th className="l col-param">Thuộc tính</th>
                  <th className="l" style={{ minWidth: 95 }}>Nhóm</th>
                  <th className="l col-val">Ví dụ trong file</th>
                  <th className="l col-desc">Ý nghĩa &amp; cách dùng</th>
                  <th className="l col-src">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                {d.schema.attrs.map((a, idx) => (
                  <tr key={`${a.scope}-${a.name}-${idx}`}>
                    <td className="l mono col-param"><b>{a.name}</b></td>
                    <td className="l"><span className="badge">{a.scope}</span></td>
                    <td className="l mono col-val dim">{a.sample}</td>
                    <td className="l col-desc">{a.desc}</td>
                    <td className="l col-src">
                      <span className={`tag ${a.used ? 'good' : ''}`} style={{ marginRight: 0 }}>
                        {a.used ? 'đang dùng' : 'bỏ qua'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="row2">
        <div className="card">
          <h2>Quy trình tiền xử lý</h2>
          <ol className="refs" style={{ marginTop: 12 }}>
            {steps(cfg?.values.diffusion.p_ic ?? 0.01, cfg?.datasets.filter((d) => d.min_frac > 0).map((d) => `${d.label} (< ${d.min_frac * 100}% số nút)`).join(', ') || '—').map(([t, x]) => <li key={t}><b>{t}.</b> {x}</li>)}
          </ol>
        </div>
        <div className="card">
          <h2>Ghi chú về cộng đồng</h2>
          {d ? (
            <ul style={{ paddingLeft: 18, color: 'var(--ink-2)', fontSize: 14.5 }}>
              <li><b>{d.label}</b>: n = {d.n.toLocaleString()}, m = {d.m.toLocaleString()}, {d.directed ? 'có hướng' : 'vô hướng (nhân đôi cạnh)'}.</li>
              <li>Cộng đồng lớn nhất {d.sizes[0]} nút, nhỏ nhất {d.sizes[d.sizes.length - 1]} nút (tỷ lệ {fmt(d.sizes[0] / d.sizes[d.sizes.length - 1], 0)}:1).</li>
              {d.nmi_louvain_truth != null && <li>NMI giữa Louvain và nhãn thật = <b>{fmt(d.nmi_louvain_truth, 2)}</b> — vì vậy tối ưu theo Louvain không bảo đảm công bằng trên nhóm thật (xem Phân tích → Robustness).</li>}
              <li>Mẫu RIS mặc định: θ = {d.theta_wc.toLocaleString()} (IC-WC), {d.theta_ic.toLocaleString()} (IC-0.01).</li>
              <li>Chạy live: {d.live ? 'được hỗ trợ' : 'không (mạng quá lớn) — xem kết quả đã lưu'}.</li>
              <li className="dim">{d.citation}</li>
            </ul>
          ) : <p className="dim">Chọn một mạng ở bảng trên.</p>}
        </div>
      </div>
    </>
  )
}
