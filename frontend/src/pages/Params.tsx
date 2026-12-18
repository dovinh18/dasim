import { useMemo, useState } from 'react'
import { Search, TriangleAlert, CheckCircle2 } from 'lucide-react'
import { M, PageHead } from '../lib'
import type { CfgItem } from '../api'
import type { PageProps } from '../App'

const show = (v: unknown) => (Array.isArray(v) ? v.join(', ') : typeof v === 'number' ? (Number.isInteger(v) ? v.toLocaleString('en-US') : String(v)) : String(v))

export default function Params({ cfg, backend }: PageProps) {
  const [q, setQ] = useState('')
  const [onlyEnv, setOnlyEnv] = useState(false)
  const snap = cfg?.batch_snapshot
  const diff = useMemo(() => {
    if (!cfg || !snap) return [] as string[]
    const out: string[] = []
    for (const g of cfg.groups) for (const i of g.items) {
      if (!i.affects_results) continue
      const old = snap.values?.[g.name]?.[i.field]
      if (JSON.stringify(old) !== JSON.stringify(i.value)) out.push(`${i.key}: ${show(old)} → ${show(i.value)}`)
    }
    return out
  }, [cfg, snap])

  if (!cfg) return <><PageHead eyebrow="Tham số" title="Thông số tính toán đầy đủ" lead="Bảng tham số được đọc từ backend (src/config.py) để luôn khớp với mã đang chạy." />
    {backend === 'down' && <div className="banner">Backend chưa chạy nên chưa có dữ liệu cấu hình.</div>}</>

  const match = (i: CfgItem) => !q || `${i.key} ${i.label} ${i.desc} ${i.used_in}`.toLowerCase().includes(q.toLowerCase())
  const nParams = cfg.groups.reduce((a, g) => a + g.items.length, 0)
  const nEnv = cfg.groups.reduce((a, g) => a + g.items.filter((i) => i.source !== 'mặc định').length, 0)

  return (
    <>
      <PageHead eyebrow="Tham số" title="Thông số tính toán đầy đủ"
        lead={<>Mọi giá trị dưới đây được backend đọc từ <code>src/config.py</code> — nguồn duy nhất cho batch, server và giao diện. Có thể ghi đè bằng biến môi trường <code>DASIM_NHÓM_TÊN</code> rồi khởi động lại server.</>} />

      <div className="kpis">
        <div className="stat"><div className="v">{nParams}</div><div className="l">tham số được quản lý tập trung</div></div>
        <div className="stat"><div className="v">{cfg.methods.length}</div><div className="l">phương pháp trong registry ({cfg.methods.filter((m) => m.live).length} chạy được live)</div></div>
        <div className="stat"><div className="v">{cfg.datasets.length}</div><div className="l">mạng ({cfg.datasets.filter((d) => d.live_max_n > 0).length} chạy được live)</div></div>
        <div className="stat"><div className="v mono" style={{ fontSize: 22 }}>{cfg.fingerprint}</div><div className="l">dấu vân tay cấu hình (chỉ gồm tham số ảnh hưởng kết quả)</div></div>
        <div className="stat"><div className="v">{nEnv}</div><div className="l">giá trị đang bị ghi đè bởi biến môi trường</div></div>
      </div>

      {snap ? (diff.length === 0 ? (
        <div className="callout" style={{ marginBottom: 20 }}><CheckCircle2 size={20} /><p><b>Khớp với kết quả đã lưu.</b> Cấu hình hiện hành trùng cấu hình ghi lúc chạy batch ({snap.saved}; dấu vân tay <span className="mono">{snap.fingerprint}</span>). {snap.note}</p></div>
      ) : (
        <div className="callout warn" style={{ marginBottom: 20 }}><TriangleAlert size={20} /><p><b>Cấu hình hiện hành khác cấu hình đã dùng cho results/*.csv.</b> Các số trong “Bảng kết quả” và “Phân tích” được tạo với giá trị cũ ({snap.saved}). Khác biệt: {diff.slice(0, 6).join(' · ')}{diff.length > 6 ? ` … (+${diff.length - 6})` : ''}</p></div>
      )) : <div className="banner">Chưa có <code>results/config_snapshot.json</code>: chạy lại <code>experiments/exp_main.py</code> để ghi cấu hình đã dùng.</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <div className="controls" style={{ marginBottom: 0 }}>
          <div className="field" style={{ marginBottom: 0, flex: 1, minWidth: 220 }}><label htmlFor="pq">Tìm tham số</label>
            <div style={{ position: 'relative' }}><Search size={14} style={{ position: 'absolute', left: 10, top: 11, color: 'var(--ink-3)' }} />
              <input id="pq" className="inp" style={{ paddingLeft: 30 }} placeholder="vd. theta, beta, imm…" value={q} onChange={(e) => setQ(e.target.value)} /></div></div>
          <label className="chk"><input type="checkbox" checked={onlyEnv} onChange={(e) => setOnlyEnv(e.target.checked)} />Chỉ giá trị bị ghi đè</label>
        </div>
      </div>

      <div className="stack">
        {cfg.groups.map((g) => {
          const items = g.items.filter((i) => match(i) && (!onlyEnv || i.source !== 'mặc định'))
          if (!items.length) return null
          return (
            <div className="card" key={g.name}>
              <h2>{g.title}</h2>
              <div className="table-wrap" style={{ marginTop: 10 }}>
                <table className="t sm params-t">
                  <thead><tr><th className="l col-param">Tham số</th><th className="l col-val">Giá trị</th><th className="l col-desc">Ý nghĩa</th><th className="l col-used">Nơi dùng</th><th className="l col-src">Nguồn</th></tr></thead>
                  <tbody>
                    {items.map((i) => (
                      <tr key={i.key}>
                        <td className="l col-param"><b>{i.label}</b><div className="dim mono" style={{ fontSize: 11 }}>{i.env}</div></td>
                        <td className="l mono col-val">{show(i.value)}{i.unit && <span className="dim"> {i.unit}</span>}
                          {i.source !== 'mặc định' && <div className="dim" style={{ fontSize: 11 }}>mặc định: {show(i.default)}</div>}</td>
                        <td className="l col-desc">{i.desc}{!i.affects_results && <span className="tag" style={{ marginLeft: 6 }}>không đổi kết quả</span>}</td>
                        <td className="l dim mono col-used" style={{ fontSize: 11.5 }}>{i.used_in}</td>
                        <td className="l">{i.source === 'mặc định' ? <span className="dim">mặc định</span> : <span className="tag warn">env</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )
        })}

        <div className="card">
          <h2>Registry phương pháp</h2>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table className="t sm">
              <thead><tr><th className="l">Khóa</th><th className="l">Nhãn</th><th className="l">Tên trong CSV</th><th className="l">Nhóm</th><th className="l">Loại</th><th>Dùng RR</th><th>Cần R_val</th><th>Live</th></tr></thead>
              <tbody>{cfg.methods.map((m) => (
                <tr key={m.key}><td className="l mono">{m.key}</td><td className="l"><span className="m"><i className="dot" style={{ background: m.color }} />{m.label}</span></td><td className="l">{m.stored}</td><td className="l dim">{m.group}</td><td className="l mono">{m.kind}</td><td>{m.uses_rr ? '✓' : '—'}</td><td>{m.needs_check ? '✓' : '—'}</td><td>{m.live ? '✓' : '—'}</td></tr>))}</tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h2>Registry mạng</h2>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table className="t sm">
              <thead><tr><th className="l">Khóa</th><th className="l">Nhãn</th><th className="l">Loại</th><th>Gộp nhóm &lt; (n)</th><th>n tối đa chạy live</th></tr></thead>
              <tbody>{cfg.datasets.map((d) => (
                <tr key={d.key}><td className="l mono">{d.key}</td><td className="l">{d.label}</td><td className="l">{d.kind}</td><td>{d.min_frac ? `${d.min_frac * 100}%` : '—'}</td><td>{d.live_max_n > 0 ? (d.live_max_n >= 1e9 ? 'không giới hạn' : d.live_max_n.toLocaleString()) : 'không chạy live'}</td></tr>))}</tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h2>Các chỉ số đo</h2>
          <ul style={{ paddingLeft: 18, color: 'var(--ink-2)', fontSize: 14.5 }}>
            <li><b>Spread</b> <M t="\sigma(S)" />: số nút kỳ vọng được kích hoạt, đo trên R_te.</li>
            <li><b># CĐ ≥1 nút / ≥{Math.round((cfg.values.objective.reach_threshold as number) * 100)}% / lan truyền</b>: số cộng đồng có ≥ 1 nút kỳ vọng kích hoạt (kể cả seed) / ≥ ngưỡng thành viên / ≥ 1 nút nhờ lan truyền (không tính seed).</li>
            <li><b>Độ phủ min, p10</b>: <M t="\min_j \sigma_j/|C_j|" /> và phân vị 10%.</li>
            <li><b>Jain</b>: <M t="(\sum x_j)^2/(J\sum x_j^2)" /> với <M t="x_j=\sigma_j/|C_j|" />.</li>
            <li><b>Trùng lặp</b>: <M t="1-\sigma(S)/\sum_{s}\sigma(\{s\})" />.</li>
          </ul>
        </div>
      </div>
    </>
  )
}
