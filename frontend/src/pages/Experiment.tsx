import { useEffect, useMemo, useRef, useState } from 'react'
import { Play, Download, RotateCcw } from 'lucide-react'
import { jget, jpost, downloadText, type Config } from '../api'
import { PageHead, Seg, fmt, modelTag } from '../lib'
import { useMainAgg, DS_LABEL, METHOD_COLOR } from '../stats'
import { BarChart, Scatter } from '../charts/Base'
import type { PageProps } from '../App'

interface Cell { mean: number; ci: number }
interface RunRow { method: string; label: string; rep: number; spread: number; reached: number; reached_any: number; reached_spread: number; min_cov: number; p10_cov: number; jain: number; overlap: number; seed_comms: number; time: number; evals: number; lam: number | null; seeds: number[] }
interface Result { config: Record<string, number | string | string[] | null>; rows: RunRow[]; agg: Record<string, Record<string, Cell>>; labels: Record<string, string> }
interface Job { status: string; progress: number; error: string | null; result: Result | null; log: { t: number; msg: string }[] }

const COLS: { key: keyof RunRow; label: string; d: number }[] = [
  { key: 'spread', label: 'Spread', d: 1 }, { key: 'reached_any', label: '# CĐ ≥1', d: 1 }, { key: 'reached_spread', label: '# CĐ lan truyền', d: 1 },
  { key: 'reached', label: '# CĐ ≥5%', d: 1 }, { key: 'min_cov', label: 'Min', d: 3 }, { key: 'p10_cov', label: 'p10', d: 3 }, { key: 'jain', label: 'Jain', d: 3 },
  { key: 'overlap', label: 'Trùng lặp', d: 3 }, { key: 'lam', label: 'λ̂', d: 2 }, { key: 'time', label: 'Thời gian (s)', d: 2 },
]

/** Form defaults are read from the server configuration (src/config.py), never typed here. */
function initialForm(c: Config) {
  const v = c.values
  const first = c.datasets.find((d) => d.live_max_n > 0)!.key
  return { dataset: first, model: v.diffusion.models[0] as string, k: v.live.default_k as number, methods: ['celf', 'ccdim', 'dalog'] as string[],
    lamMode: 'beta' as 'beta' | 'lam', beta: Math.round(v.lambda.beta_main * 100), lam: v.lambda.lambda_side as number, eps: v.objective.eps as number, tau: v.objective.tau as number,
    pIc: v.diffusion.p_ic as number, theta: '', reps: v.live.default_reps as number, seed: 0 }
}

export default function Experiment({ backend, cfg }: PageProps) {
  if (!cfg) return <PageHead eyebrow="Thực nghiệm" title="Chạy thực nghiệm trực tiếp" lead="Cần backend để nạp cấu hình và chạy thuật toán." />
  return <Form backend={backend} cfg={cfg} />
}

function Form({ backend, cfg }: { backend: PageProps['backend']; cfg: Config }) {
  const [f, setF] = useState(() => initialForm(cfg))
  const V = cfg.values
  const liveMethods = cfg.methods.filter((m) => m.live)
  const groups = [...new Set(liveMethods.map((m) => m.group))]
  const byKey = Object.fromEntries(cfg.methods.map((m) => [m.key, m]))
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((s) => ({ ...s, [k]: v }))
  const [job, setJob] = useState<Job | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const logRef = useRef<HTMLDivElement>(null)
  const es = useRef<EventSource | null>(null)
  const live = (d: string) => (cfg.datasets.find((x) => x.key === d)?.live_max_n ?? 0) > 0
  const { agg: stored } = useMainAgg(f.model as 'wc' | 'ic')

  useEffect(() => { logRef.current?.scrollTo(0, 1e6) }, [job?.log.length])
  useEffect(() => () => es.current?.close(), [])

  const run = async () => {
    setErr(null); setBusy(true); setJob({ status: 'queued', progress: 0, error: null, result: null, log: [] })
    try {
      const body = { dataset: f.dataset, model: f.model, k: f.k, methods: f.methods, reps: f.reps, beta: f.beta / 100, lam: f.lamMode === 'lam' ? f.lam : null, eps: f.eps, tau: f.tau, p_ic: f.model === 'ic' ? f.pIc : null, theta: f.theta ? Number(f.theta) : null, seed: f.seed }
      const { job_id } = await jpost<{ job_id: string }>('/run', body)
      es.current?.close()
      const src = new EventSource(`/api/run/${job_id}/stream`)
      es.current = src
      src.onmessage = async (ev) => {
        const m = JSON.parse(ev.data)
        if (m.type === 'log') setJob((j) => (j ? { ...j, log: [...j.log, { t: m.t, msg: m.msg }] } : j))
        else if (m.type === 'progress') setJob((j) => (j ? { ...j, progress: m.progress, status: m.status } : j))
        else if (m.type === 'end') {
          src.close()
          const full = await jget<Job & { log: Job['log'] }>(`/run/${job_id}`)
          setJob(full); setBusy(false)
        }
      }
      src.onerror = () => { src.close(); setBusy(false) }
    } catch (e) { setErr(String((e as Error).message)); setBusy(false); setJob(null) }
  }

  const res = job?.result
  const rows = useMemo(() => {
    if (!res) return []
    return res.config.methods ? (res.config.methods as string[]).map((m) => ({ key: m, label: res.labels[m], a: res.agg[m] })) : []
  }, [res])
  const storedCell = (key: string, col: string) => stored?.[f.dataset]?.[byKey[key].stored]?.[f.k]?.[col]

  const toggleM = (k: string) => set('methods', f.methods.includes(k) ? f.methods.filter((x) => x !== k) : [...f.methods, k])
  const csv = () => {
    if (!res) return
    const cols = ['method', 'rep', 'spread', 'reached', 'reached_any', 'reached_spread', 'min_cov', 'p10_cov', 'jain', 'overlap', 'seed_comms', 'lam', 'time', 'evals', 'seeds']
    const lines = [cols.join(',')].concat(res.rows.map((r) => cols.map((c) => { const v = (r as unknown as Record<string, unknown>)[c]; return Array.isArray(v) ? `"${v.join(' ')}"` : v ?? '' }).join(',')))
    downloadText(`dasim_${f.dataset}_${f.model}_k${f.k}.csv`, lines.join('\n'))
  }

  return (
    <>
      <PageHead eyebrow="Thực nghiệm" title="Chạy thực nghiệm trực tiếp" lead={<>Cấu hình được gửi tới backend Python và chạy bằng đúng mã <code>src/</code> của đề tài (RIS phân tầng, CELF, các baseline). Kết quả đối chiếu với giá trị đã lưu ở cùng cấu hình.</>} />
      <div className="split">
        <div className="card sticky">
          <h2>Cấu hình</h2>
          <div className="field"><label htmlFor="ds">Mạng</label>
            <select id="ds" className="inp" value={f.dataset} onChange={(e) => set('dataset', e.target.value)}>
              {cfg.datasets.map((d) => <option key={d.key} value={d.key} disabled={!live(d.key)}>{d.label}{live(d.key) ? '' : ' (chỉ xem kết quả lưu sẵn)'}</option>)}
            </select></div>
          <div className="fgrid">
            <Seg label="Xác suất cạnh (IC)" value={f.model} onChange={(v) => set('model', v)} options={(V.diffusion.models as string[]).map((m) => ({ v: m, l: modelTag(m, V.diffusion.p_ic) }))} />
            <div className="field"><label htmlFor="k">k = {f.k}</label><input id="k" className="range" type="range" min={1} max={V.live.max_k} value={f.k} onChange={(e) => set('k', +e.target.value)} /></div>
          </div>
          <div className="field"><span className="lbl">Phương pháp</span>
            {groups.map((g) => (
              <div key={g} style={{ marginBottom: 6 }}>
                <div className="dim" style={{ fontSize: 12, margin: '6px 0 2px' }}>{g}</div>
                {liveMethods.filter((m) => m.group === g).map((m) => (
                  <label className="chk" key={m.key}><input type="checkbox" checked={f.methods.includes(m.key)} onChange={() => toggleM(m.key)} />{m.label}{m.tag && <span className="tag">{m.tag}</span>}</label>
                ))}
              </div>
            ))}
          </div>
          <Seg label="Chọn λ" value={f.lamMode} onChange={(v) => set('lamMode', v)} options={[{ v: 'beta', l: 'Theo ngân sách β' }, { v: 'lam', l: 'λ cố định' }]} />
          <div className="field" style={{ marginTop: 12 }}>
            {f.lamMode === 'beta'
              ? <><label htmlFor="beta">β = {f.beta}% spread chấp nhận mất</label><input id="beta" className="range" type="range" min={1} max={Math.round(V.live.beta_max * 100)} value={f.beta} onChange={(e) => set('beta', +e.target.value)} /></>
              : <><label htmlFor="lam">λ = {f.lam}</label><input id="lam" className="range" type="range" min={0} max={1} step={V.lambda.grid[0]} value={f.lam} onChange={(e) => set('lam', +e.target.value)} /></>}
          </div>
          <div className="fgrid">
            <div className="field"><label htmlFor="eps">ε (h = log)</label><select id="eps" className="inp" value={f.eps} onChange={(e) => set('eps', +e.target.value)}>{[...new Set([...(V.objective.eps_choices as number[]), f.eps])].sort((a, b) => a - b).map((x) => <option key={x}>{x}</option>)}</select></div>
            <div className="field"><label htmlFor="tau">τ (h = sat)</label><select id="tau" className="inp" value={f.tau} onChange={(e) => set('tau', +e.target.value)}>{[...new Set([...(V.objective.tau_choices as number[]), f.tau])].sort((a, b) => a - b).map((x) => <option key={x}>{x}</option>)}</select></div>
            <div className="field"><label htmlFor="th">θ (RR-set)</label><input id="th" className="inp" placeholder="mặc định" value={f.theta} onChange={(e) => set('theta', e.target.value.replace(/\D/g, ''))} /><span className="hint">trống = θ_opt (theo n và mô hình)</span></div>
            <div className="field"><label htmlFor="reps">Số lần lặp ≤ {V.live.max_reps}</label><input id="reps" className="inp" type="number" min={1} max={V.live.max_reps} value={f.reps} onChange={(e) => set('reps', Math.max(1, Math.min(V.live.max_reps, +e.target.value || 1)))} /></div>
            {f.model === 'ic' && <div className="field"><label htmlFor="pic">p (IC đều)</label><input id="pic" className="inp" type="number" step="0.005" min={0.001} max={1} value={f.pIc} onChange={(e) => set('pIc', Math.min(1, Math.max(0.001, +e.target.value || V.diffusion.p_ic)))} /><span className="hint">mặc định {V.diffusion.p_ic}</span></div>}
          </div>
          <div className="pill-row">
            <button className="btn primary" onClick={run} disabled={busy || backend !== 'up' || !f.methods.length}><Play size={15} /> {busy ? 'Đang chạy…' : 'Chạy'}</button>
            {cfg.presets.map((p) => (
              <button key={p.key} className="btn" title={`${DS_LABEL[p.dataset]}, ${modelTag(p.model)}, k = ${p.k}`}
                onClick={() => setF({ ...f, dataset: p.dataset, model: p.model, k: p.k, methods: p.methods, reps: p.reps, lamMode: 'beta', beta: p.beta })}><RotateCcw size={14} /> {p.label}</button>
            ))}
          </div>
          {err && <p style={{ color: 'var(--bad)', fontSize: 13, marginTop: 10 }}>{err}</p>}
        </div>

        <div className="stack">
          <div className="card">
            <div className="card-h"><div><h2>Tiến trình</h2><p className="sub" style={{ margin: 0 }}>{job ? `${job.status}${job.error ? ' — ' + job.error : ''}` : 'Chưa chạy'}</p></div><span className="badge">{Math.round((job?.progress ?? 0) * 100)}%</span></div>
            <div className="pbar"><i style={{ width: `${(job?.progress ?? 0) * 100}%` }} /></div>
            <div className="logbox" ref={logRef} style={{ marginTop: 12 }} aria-live="polite">
              {job?.log.length ? job.log.map((l, i) => <div key={i}><span className="tt">{l.t.toFixed(1)}s</span>{l.msg}</div>) : <span className="tt">Nhật ký sẽ hiện ở đây khi chạy.</span>}
            </div>
          </div>

          {res && (
            <>
              <div className="card">
                <div className="card-h"><div><h2>Kết quả — {DS_LABEL[f.dataset]}, {modelTag(f.model, f.pIc)}, k = {f.k}</h2><p className="sub" style={{ margin: 0 }}>Trung bình ± CI 95% trên {String(res.config.reps)} lần lặp; θ = {Number(res.config.theta).toLocaleString()}, R_te = {Number(res.config.theta_eval).toLocaleString()}. “Đã lưu” = trung bình 10 lần lặp trong <code>main_{f.model}.csv</code>.</p></div>
                  <button className="btn sm" onClick={csv}><Download size={13} /> CSV</button></div>
                <div className="table-wrap"><table className="t sm">
                  <thead><tr><th className="l">Phương pháp</th>{COLS.map((c) => <th key={c.key} style={c.key === 'lam' ? { textTransform: 'none' } : undefined}>{c.label}</th>)}<th>Đã lưu: spread</th><th>Đã lưu: # CĐ≥1</th></tr></thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.key} className={r.key === 'dalog' ? 'hl' : ''}>
                        <td className="l"><span className="m"><i className="dot" style={{ background: METHOD_COLOR[byKey[r.key].stored] }} />{r.label}</span></td>
                        {COLS.map((c) => { const a = r.a?.[c.key === 'time' ? 'time' : c.key]; return <td key={c.key}>{a ? <>{fmt(a.mean, c.d)}{a.ci > 0 && <span className="dim ci"> ±{fmt(a.ci, c.d)}</span>}</> : '—'}</td> })}
                        <td className="dim">{storedCell(r.key, 'spread') ? fmt(storedCell(r.key, 'spread')!.mean, 1) : '—'}</td>
                        <td className="dim">{storedCell(r.key, 'reached_any') ? fmt(storedCell(r.key, 'reached_any')!.mean, 1) : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table></div>
              </div>
              <div className="row2">
                <BarChart title="Số cộng đồng chạm tới (≥ 1 nút kỳ vọng)" xLabel="# cộng đồng" xFmt={(v) => fmt(v, 0)}
                  bars={rows.map((r) => ({ label: r.label, value: r.a.reached_any?.mean ?? 0, ci: r.a.reached_any?.ci, color: METHOD_COLOR[byKey[r.key].stored] ?? 'var(--accent)' }))} />
                <Scatter title="Đánh đổi spread – độ đều" sub="Mỗi chấm là một lần lặp; trục tung = Jain" xLabel="Spread" yLabel="Jain" xFmt={(v) => fmt(v, 0)} yFmt={(v) => fmt(v, 2)}
                  groups={rows.map((r) => ({ name: r.label, color: METHOD_COLOR[byKey[r.key].stored] ?? 'var(--accent)', pts: res.rows.filter((x) => x.method === r.key).map((x) => ({ x: x.spread, y: x.jain, r: 5, tip: `spread ${fmt(x.spread, 1)} · Jain ${fmt(x.jain, 3)} · ${x.reached_any} CĐ` })) }))} />
              </div>
            </>
          )}
        </div>
      </div>
    </>
  )
}
