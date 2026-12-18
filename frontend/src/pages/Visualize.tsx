import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { Play, Pause, RotateCw, SkipBack, SkipForward } from 'lucide-react'
import { cv, jpost, useGet, type Config } from '../api'
import { PageHead, Seg, fmt, modelTag, M } from '../lib'
import GraphCanvas, { commColor, type GraphData } from '../charts/GraphCanvas'
import { LineChart, BarChart } from '../charts/Base'
import type { PageProps } from '../App'

/* ───────── shared data hooks ───────── */
interface SeedsOut { seeds: number[]; lam: number | null; time: number; evals: number; sigma: number; cov: number[]; reached: number; act: number[]; label: string }
interface GraphOut extends GraphData { n: number; m: number; sampled: boolean; shown: number; J: number; sizes: number[]; name: string }
const memo = new Map<string, Promise<unknown>>()
function usePost<T>(path: string, body: object | null) {
  const key = body ? path + JSON.stringify(body) : ''
  const [state, set] = useState<{ data: T | null; error: string | null; key: string }>({ data: null, error: null, key: '' })
  useEffect(() => {
    if (!body) return
    let alive = true
    let p = memo.get(key) as Promise<T> | undefined
    if (!p) { p = jpost<T>(path, body); memo.set(key, p); p.catch(() => memo.delete(key)) }
    p.then((d) => alive && set({ data: d, error: null, key })).catch((e) => alive && set({ data: null, error: String(e.message), key }))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  const fresh = state.key === key
  return { data: fresh ? state.data : null, error: fresh ? state.error : null, loading: !!body && !(fresh && (state.data || state.error)) }
}

const MODES = [
  { v: 'seeds', l: 'Mạng + seed' }, { v: 'cascade', l: 'Lan truyền' }, { v: 'celf', l: 'Chọn seed (CELF)' }, { v: 'rr', l: 'RR-set' },
]
/** The server configuration (src/config.py): datasets, methods and limits are read from it. */
const CfgCtx = createContext<Config>(null as unknown as Config)
const useVizMethods = () => useContext(CfgCtx).methods.filter((m) => m.viz && m.live).map((m) => ({ v: m.key, l: m.label }))
const modelLabel = (cfg: Config, m: string) => modelTag(m, cfg.values.diffusion.p_ic)

function Loading({ what }: { what: string }) {
  return <div className="canvas-wrap" style={{ minHeight: 260, display: 'grid', placeItems: 'center' }}><span className="dim">Đang tính {what}…</span></div>
}

function useCommon(ds: string, model: string, seedsForInclude: number[] = []) {
  const inc = seedsForInclude.length ? `&include=${seedsForInclude.join(',')}` : ''
  return useGet<GraphOut>(`/graph/${ds}?model=${model}${inc}`)
}

/* ───────── mode 1: network + seeds, two methods side by side ───────── */
function SeedsMode({ ds, model, k, beta }: { ds: string; model: string; k: number; beta: number }) {
  const cfg = useContext(CfgCtx)
  const METHODS = useVizMethods()
  const [a, setA] = useState('celf'), [b, setB] = useState('dalog')
  const A = usePost<SeedsOut>('/visual/seeds', { dataset: ds, model, method: a, k, beta: beta / 100 })
  const B = usePost<SeedsOut>('/visual/seeds', { dataset: ds, model, method: b, k, beta: beta / 100 })
  const g = useCommon(ds, model, [...(A.data?.seeds ?? []), ...(B.data?.seeds ?? [])])
  const view = (R: ReturnType<typeof usePost<SeedsOut>>) => {
    if (!g.data || !R.data) return <Loading what="seed và xác suất kích hoạt" />
    const seeds = new Set(R.data.seeds)
    return (
      <GraphCanvas g={g.data} caption={`${R.data.label}${R.data.lam != null ? ` · λ̂ = ${R.data.lam.toFixed(2)}` : ''}`} ratio={0.8}
        style={(i) => { const id = g.data!.ids[i]; return { alpha: seeds.has(id) ? 1 : 0.1 + 0.9 * Math.min(1, R.data!.act[id]), ring: seeds.has(id) ? 'seed' : undefined, r: seeds.has(id) ? 7 : undefined } }}
        tip={(i) => { const id = g.data!.ids[i]; return `Nút ${id} · cộng đồng ${g.data!.comm[i] + 1} · P(kích hoạt) = ${fmt(R.data!.act[id], 2)}${seeds.has(id) ? ' · SEED' : ''}` }} />
    )
  }
  const J = g.data?.J ?? 0
  const series = [A, B].map((R, i) => ({
    name: R.data?.label ?? (i ? b : a), color: i ? 'var(--c-dalog)' : 'var(--c-im)', bold: !!i, marker: false,
    pts: (R.data?.cov ?? []).map((c, j) => ({ x: j + 1, y: c, tip: `cộng đồng ${j + 1}: ${fmt(c * 100, 1)}% thành viên được kích hoạt` })),
  }))
  return (
    <div className="stack">
      <div className="controls">
        <Seg label="Phương pháp trái" value={a} onChange={setA} options={METHODS} />
        <Seg label="Phương pháp phải" value={b} onChange={setB} options={METHODS} />
      </div>
      <div className="row2">{view(A)}{view(B)}</div>
      {g.data?.sampled && <p className="note" style={{ margin: 0 }}>Mạng lớn: chỉ vẽ {g.data.shown.toLocaleString()} / {g.data.n.toLocaleString()} nút (mẫu phân tầng theo cộng đồng, ưu tiên bậc cao, luôn gồm seed). Số liệu bên dưới tính trên toàn mạng.</p>}
      <div className="row2">
        {[A, B].map((R, i) => R.data && (
          <div className="kpis" key={i} style={{ marginBottom: 0 }}>
            <div className="stat"><div className="v">{fmt(R.data.sigma, 1)}</div><div className="l">{R.data.label}: spread (MC {cfg.values.viz.mc_runs_activation} lần)</div></div>
            <div className="stat"><div className="v">{R.data.reached}<small>/ {J}</small></div><div className="l">cộng đồng ≥ 5% được phủ</div></div>
            <div className="stat"><div className="v">{fmt(R.data.time, 2)}<small>s</small></div><div className="l">{R.data.evals.toLocaleString()} lần đánh giá lợi ích biên</div></div>
          </div>
        ))}
      </div>
      {A.error || B.error ? <p style={{ color: 'var(--bad)' }}>{A.error ?? B.error}</p> : null}
      <LineChart title="Độ phủ từng cộng đồng" sub="Tỷ lệ thành viên kỳ vọng được kích hoạt; cộng đồng sắp xếp từ lớn đến nhỏ" series={series} xLabel="Cộng đồng (lớn → nhỏ)" yLabel="Độ phủ σ_j / |C_j|" yFmt={(v) => `${fmt(v * 100, 0)}%`} xFmt={(v) => String(Math.round(v))} yDomain={[0, 1]} />
    </div>
  )
}

/* ───────── mode 2: cascade ───────── */
interface CascadeOut { steps: number[][]; total: number; comms: number[]; J: number }
function CascadeMode({ ds, model, k, beta }: { ds: string; model: string; k: number; beta: number }) {
  const cfg = useContext(CfgCtx)
  const METHODS = useVizMethods()
  const [method, setMethod] = useState('dalog')
  const [rseed, setRseed] = useState(0)
  const S = usePost<SeedsOut>('/visual/seeds', { dataset: ds, model, method, k, beta: beta / 100 })
  const C = usePost<CascadeOut>('/visual/cascade', S.data ? { dataset: ds, model, seeds: S.data.seeds, seed: rseed } : null)
  const g = useCommon(ds, model, S.data?.seeds)
  const [t, setT] = useState(0)
  const [play, setPlay] = useState(false)
  const timer = useRef<number | null>(null)
  const T = C.data ? C.data.steps.length - 1 : 0
  useEffect(() => { setT(0); setPlay(false) }, [C.data])
  useEffect(() => {
    if (!play) return
    timer.current = window.setInterval(() => setT((x) => { if (x >= T) { setPlay(false); return x } return x + 1 }), 900)
    return () => { if (timer.current) clearInterval(timer.current) }
  }, [play, T])
  const stepOf = new Map<number, number>()
  C.data?.steps.forEach((st, i) => st.forEach((v) => stepOf.set(v, i)))
  const cum = C.data ? C.data.steps.slice(0, t + 1).reduce((a, s) => a + s.length, 0) : 0
  const seeds = new Set(S.data?.seeds)
  return (
    <div className="split-r">
      <div className="stack">
        <div className="controls">
          <Seg label="Phương pháp chọn seed" value={method} onChange={setMethod} options={METHODS} />
          <div className="pill-row" style={{ alignSelf: 'flex-end' }}>
            <button className="btn sm" onClick={() => { setT(0) }} aria-label="Về đầu"><SkipBack size={14} /></button>
            <button className="btn sm primary" onClick={() => { if (t >= T) setT(0); setPlay((p) => !p) }}>{play ? <Pause size={14} /> : <Play size={14} />} {play ? 'Dừng' : 'Chạy'}</button>
            <button className="btn sm" onClick={() => setT((x) => Math.min(T, x + 1))} aria-label="Bước kế"><SkipForward size={14} /></button>
            <button className="btn sm" onClick={() => setRseed((x) => x + 1)}><RotateCw size={13} /> Mẫu khác</button>
          </div>
        </div>
        {g.data && C.data ? (
          <GraphCanvas g={g.data} ratio={0.82} caption={`Bước ${t} / ${T}`}
            style={(i) => { const id = g.data!.ids[i]; const s = stepOf.get(id); const on = s != null && s <= t
              return { alpha: on ? 1 : 0.08, ring: seeds.has(id) ? 'seed' : on && s === t && t > 0 ? 'new' : undefined, r: seeds.has(id) ? 7 : undefined } }}
            tip={(i) => { const id = g.data!.ids[i]; const s = stepOf.get(id); return `Nút ${id} · ${s == null ? 'không bị kích hoạt' : s === 0 ? 'seed' : `kích hoạt ở bước ${s}`}` }} />
        ) : <Loading what="cascade" />}
        <input className="range" type="range" min={0} max={T} value={t} onChange={(e) => { setPlay(false); setT(+e.target.value) }} aria-label="Bước lan truyền" />
      </div>
      <div className="stack">
        <div className="kpis kpis-2" style={{ marginBottom: 0 }}>
          <div className="stat"><div className="v">{cum}</div><div className="l">nút đã kích hoạt (toàn mạng)</div></div>
          <div className="stat"><div className="v">{C.data ? C.data.comms[t] : 0}<small>/ {C.data?.J ?? '…'}</small></div><div className="l">cộng đồng đã chạm tới</div></div>
        </div>
        {C.data && (
          <LineChart title="Tiến trình theo bước" sub={`Một realization của IC, ${modelTag(model, cfg.values.diffusion.p_ic)}; tổng ${C.data.total} nút kích hoạt (kỳ vọng σ ≈ ${S.data ? fmt(S.data.sigma, 0) : '…'})`}
            series={[
              { name: 'Nút đã kích hoạt', color: 'var(--c-dalog)', bold: true, pts: C.data.steps.map((_, i) => ({ x: i, y: C.data!.steps.slice(0, i + 1).reduce((a, s) => a + s.length, 0) })) },
            ]} xLabel="Bước lan truyền" yLabel="Số nút" height={240} legend={false} xFmt={(v) => String(Math.round(v))} />
        )}
        {C.data && (
          <LineChart title="Số cộng đồng được chạm tới" series={[{ name: 'Cộng đồng', color: 'var(--c-welfare)', bold: true, pts: C.data.comms.map((c, i) => ({ x: i, y: c })) }]} xLabel="Bước lan truyền" yLabel="# cộng đồng" height={220} legend={false} xFmt={(v) => String(Math.round(v))} yDomain={[0, C.data.J]} />
        )}
        <p className="note" style={{ margin: 0 }}>Mỗi cạnh u→v được thử đúng một lần khi u được kích hoạt, với xác suất p(u→v) trong mô hình IC: {model === 'wc' ? 'IC-WC, p = 1/indeg(v)' : `IC-${cfg.values.diffusion.p_ic}, p đều`}.</p>
      </div>
    </div>
  )
}

/* ───────── mode 3: CELF step by step ───────── */
interface Step { step: number; node: number; gain: number; sigma: number; F: number; cov: number[]; reevals: number; greedy_evals: number; top: { node: number; bound: number; fresh: boolean }[] }
interface TraceOut { seeds: number[]; steps: Step[]; evals: number; greedy_evals: number; time: number; lam: number | null; sizes: number[]; n: number; theta: number; label: string }
function CelfMode({ ds, model, k, beta }: { ds: string; model: string; k: number; beta: number }) {
  const METHODS = useVizMethods()
  const [method, setMethod] = useState('dalog')
  const kk = Math.min(k, cv('live', 'trace_max_k', 20))
  const T = usePost<TraceOut>('/visual/trace', { dataset: ds, model, method, k: kk, beta: beta / 100 })
  const g = useCommon(ds, model, T.data?.seeds)
  const [s, setS] = useState(1)
  useEffect(() => setS(1), [T.data])
  const st = T.data?.steps[s - 1]
  const chosen = new Set(T.data?.seeds.slice(0, s))
  const covNow = st?.cov ?? []
  return (
    <div className="stack">
      <div className="controls">
        <Seg label="Hàm mục tiêu" value={method} onChange={setMethod} options={METHODS.filter((m) => ['celf', 'ccdim', 'dalog'].includes(m.v))} />
        <div className="ctl"><span className="lbl">Bước chọn seed (k ≤ {cv('live', 'trace_max_k', 20)})</span>
          <div className="timeline">{T.data?.steps.map((x) => <button key={x.step} aria-pressed={x.step === s} onClick={() => setS(x.step)}>{x.step}</button>)}</div></div>
      </div>
      {T.error && <p style={{ color: 'var(--bad)' }}>{T.error}</p>}
      <div className="split-r">
        <div className="stack">
          {g.data && T.data ? (
            <GraphCanvas g={g.data} ratio={0.74} caption={`Sau bước ${s}: ${chosen.size} seed`}
              style={(i) => { const id = g.data!.ids[i]; const isNew = st?.node === id
                return { alpha: chosen.has(id) ? 1 : 0.55, ring: isNew ? 'new' : chosen.has(id) ? 'seed' : undefined, r: chosen.has(id) ? 7 : undefined } }}
              tip={(i) => { const id = g.data!.ids[i]; const idx = T.data!.seeds.indexOf(id); return `Nút ${id} · cộng đồng ${g.data!.comm[i] + 1}${idx >= 0 ? ` · được chọn ở bước ${idx + 1}` : ''}` }} />
          ) : <Loading what="vết CELF" />}
          {T.data && (
            <div className="row2">
              <LineChart title="Lợi ích biên của seed được chọn" sub="Giảm dần: tính submodular" series={[{ name: 'Δ F', color: 'var(--c-dalog)', bold: true, pts: T.data.steps.map((x) => ({ x: x.step, y: x.gain })) }]} xLabel="Bước" yLabel="Lợi ích biên" height={230} legend={false} xFmt={(v) => String(Math.round(v))} yFmt={(v) => fmt(v, 3)} />
              <LineChart title="Giá trị mục tiêu F(S) và spread" series={[
                { name: 'F(S)', color: 'var(--c-dalog)', bold: true, pts: T.data.steps.map((x) => ({ x: x.step, y: x.F })) },
              ]} sub="F tăng đơn điệu theo số seed" xLabel="Bước" yLabel="F(S)" height={230} legend={false} xFmt={(v) => String(Math.round(v))} yFmt={(v) => fmt(v, 2)} />
            </div>
          )}
        </div>
        <div className="stack">
          {T.data && st && (
            <>
              <div className="kpis kpis-2" style={{ marginBottom: 0 }}>
                <div className="stat"><div className="v">#{st.node}</div><div className="l">seed thứ {st.step}, lợi ích biên {fmt(st.gain, 4)}</div></div>
                <div className="stat"><div className="v">{fmt(st.sigma, 1)}</div><div className="l">σ(S) theo mẫu RIS (θ = {T.data.theta.toLocaleString()})</div></div>
                <div className="stat"><div className="v">{st.reevals}</div><div className="l">đánh giá lại ở bước này (CELF) so với {st.greedy_evals.toLocaleString()} (greedy)</div></div>
                <div className="stat"><div className="v">{fmt(T.data.greedy_evals / T.data.evals, 1)}<small>×</small></div><div className="l">tổng đánh giá: {T.data.evals.toLocaleString()} so với {T.data.greedy_evals.toLocaleString()}</div></div>
              </div>
              <div className="card">
                <h2>Hàng đợi lười (lazy) trước bước {st.step}</h2>
                <p className="sub">Cận trên cũ của lợi ích biên; CELF chỉ tính lại ứng viên đứng đầu cho tới khi giá trị mới vẫn đứng đầu.</p>
                <div className="table-wrap"><table className="t sm"><thead><tr><th className="l">Ứng viên</th><th>Cận trên</th><th>Trạng thái</th></tr></thead>
                  <tbody>{st.top.map((x) => <tr key={x.node} className={x.node === st.node ? 'hl' : ''}><td className="l">#{x.node}</td><td>{fmt(x.bound, 4)}</td><td>{x.node === st.node ? 'được chọn' : x.fresh ? 'đã cập nhật' : 'cũ (stale)'}</td></tr>)}</tbody></table></div>
              </div>
              <BarChart title={`Độ phủ cộng đồng sau bước ${s}`} sub="Chỉ 14 cộng đồng lớn nhất" xLabel="σ_j / |C_j|" domain={[0, 1]} xFmt={(v) => `${fmt(v * 100, 0)}%`}
                bars={covNow.slice(0, 14).map((c, j) => ({ label: `Cộng đồng ${j + 1} (${T.data!.sizes[j]} nút)`, value: Math.min(1, c), color: commColor(j, document.documentElement.dataset.theme === 'dark') }))} />
            </>
          )}
        </div>
      </div>
    </div>
  )
}

/* ───────── mode 4: RR-sets ───────── */
interface RROut { theta: number; avg_size: number; sets: { root: number; comm: number; weight: number; nodes: number[]; covered: boolean }[]; ids: number[]; comm: number[]; x: number[]; y: number[]; edges: number[]; sigma_ris: number; sigma_mc: number; sigma_j_ris: number[]; sigma_j_mc: number[]; sizes: number[]; n: number; J: number }
function RRMode({ ds, model, k, beta }: { ds: string; model: string; k: number; beta: number }) {
  const [seedN, setSeedN] = useState(0)
  const S = usePost<SeedsOut>('/visual/seeds', { dataset: ds, model, method: 'dalog', k: Math.min(k, cv('live', 'rr_demo_max_k', 12)), beta: beta / 100 })
  const R = usePost<RROut>('/visual/rrsets', S.data ? { dataset: ds, model, seeds: S.data.seeds, seed: 3 + seedN } : null)
  const [sel, setSel] = useState(0)
  useEffect(() => setSel(0), [R.data])
  const cur = R.data?.sets[sel]
  const members = new Set(cur?.nodes)
  const seeds = new Set(S.data?.seeds)
  const dark = document.documentElement.dataset.theme === 'dark'
  return (
    <div className="split-r">
      <div className="stack">
        <div className="controls"><button className="btn sm" onClick={() => setSeedN((x) => x + 1)}><RotateCw size={13} /> Lấy mẫu khác</button>
          <span className="dim" style={{ fontSize: 13 }}>Seed: DA-log, k = {Math.min(k, cv('live', 'rr_demo_max_k', 12))}, β = {beta}%</span></div>
        {R.data ? (
          <GraphCanvas g={{ ids: R.data.ids, comm: R.data.comm, deg: R.data.ids.map(() => 6), x: R.data.x, y: R.data.y, edges: R.data.edges }} ratio={0.78}
            caption={cur ? `RR-set #${sel + 1}: gốc ${cur.root}, ${cur.nodes.length} nút` : ''}
            style={(i) => { const id = R.data!.ids[i]; const inSet = members.has(id)
              return { alpha: inSet ? 1 : 0.14, color: inSet ? commColor(R.data!.comm[i], dark) : undefined, ring: id === cur?.root ? 'hl' : seeds.has(id) && inSet ? 'seed' : undefined, r: inSet ? 6 : 3.5 } }}
            tip={(i) => { const id = R.data!.ids[i]; return `Nút ${id}${id === cur?.root ? ' · GỐC' : ''}${seeds.has(id) ? ' · seed' : ''}${members.has(id) ? ' · thuộc RR-set' : ''}` }} />
        ) : <Loading what="RR-set" />}
        <div className="callout">
          <span />
          <p><b>Cách đọc.</b> RR-set của gốc <i>r</i> là tập các nút mà nếu làm seed thì sẽ kích hoạt <i>r</i> (đi ngược theo cạnh). Vòng đỏ = gốc, vòng nét đứt = seed. Một RR-set “được phủ” nếu chứa ít nhất một seed; σ(S) ≈ tổng trọng số các RR-set được phủ, với trọng số của tầng s là <M t="|C_s|/\theta_s" />.</p>
        </div>
      </div>
      <div className="stack">
        {R.data && (
          <>
            <div className="card">
              <h2>{R.data.sets.length} RR-set mẫu (từ θ = {R.data.theta})</h2>
              <p className="sub">Kích thước RR trung bình của mẫu: {fmt(R.data.avg_size, 1)} nút. Bấm một dòng để xem.</p>
              <div className="table-wrap"><table className="t sm"><thead><tr><th className="l">#</th><th className="l">Gốc</th><th>CĐ</th><th>Kích thước</th><th>Trọng số</th><th>Được phủ</th></tr></thead>
                <tbody>{R.data.sets.map((s, i) => <tr key={i} className={i === sel ? 'hl' : ''} onClick={() => setSel(i)} style={{ cursor: 'pointer' }}>
                  <td className="l">{i + 1}</td><td className="l">{s.root}</td><td>{s.comm + 1}</td><td>{s.nodes.length}</td><td>{fmt(s.weight, 1)}</td><td>{s.covered ? '✓' : '—'}</td></tr>)}</tbody></table></div>
            </div>
            <div className="card">
              <h2>Ước lượng từ mẫu nhỏ so với mô phỏng</h2>
              <p className="sub">Mẫu θ = {R.data.theta} so với Monte Carlo {cv('viz', 'mc_runs_rr', 2000)} lần; θ lớn hơn thì sai số nhỏ hơn.</p>
              <div className="kpis kpis-2" style={{ marginBottom: 0 }}>
                <div className="stat"><div className="v">{fmt(R.data.sigma_ris, 1)}</div><div className="l">σ(S) theo RIS phân tầng</div></div>
                <div className="stat"><div className="v">{fmt(R.data.sigma_mc, 1)}</div><div className="l">σ(S) theo Monte Carlo</div></div>
              </div>
              <div className="table-wrap" style={{ marginTop: 12, maxHeight: 220, overflow: 'auto' }}><table className="t sm">
                <thead><tr><th className="l">CĐ</th><th>|C|</th><th>σ_j (RIS)</th><th>σ_j (MC)</th></tr></thead>
                <tbody>{R.data.sigma_j_ris.slice(0, 12).map((v, j) => <tr key={j}><td className="l">{j + 1}</td><td>{R.data!.sizes[j]}</td><td>{fmt(v, 1)}</td><td>{fmt(R.data!.sigma_j_mc[j], 1)}</td></tr>)}</tbody></table></div>
            </div>
          </>
        )}
        {R.error && <p style={{ color: 'var(--bad)' }}>{R.error}</p>}
      </div>
    </div>
  )
}

/* ───────── page ───────── */
export default function Visualize({ backend, cfg }: PageProps) {
  if (backend !== 'up' || !cfg) return <PageHead eyebrow="Visualize" title="Trực quan hóa trên mạng thật" lead="Cần backend để tính seed, cascade và RR-set." />
  return <CfgCtx.Provider value={cfg}><Inner cfg={cfg} /></CfgCtx.Provider>
}

function Inner({ cfg }: { cfg: Config }) {
  const V = cfg.values
  const liveDs = cfg.datasets.filter((d) => d.live_max_n > 0)
  const [ds, setDs] = useState(cfg.presets[0]?.dataset ?? liveDs[0].key)
  const [model, setModel] = useState<string>(V.diffusion.models[0])
  const [k, setK] = useState(Math.min(10, V.live.visual_max_k))
  const [beta, setBeta] = useState(Math.round(V.lambda.beta_main * 100))
  const [mode, setMode] = useState('seeds')
  const common = { ds, model, k, beta }
  return (
    <>
      <PageHead eyebrow="Visualize" title="Trực quan hóa trên mạng thật"
        lead="Mạng tô màu theo cộng đồng; seed do chính thuật toán của đề tài chọn. Độ đậm của nút = xác suất bị kích hoạt." />
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="controls" style={{ marginBottom: 0 }}>
          <Seg label="Mạng" value={ds} onChange={setDs} options={liveDs.map((d) => ({ v: d.key, l: d.label }))} />
          <Seg label="Xác suất cạnh (IC)" value={model} onChange={setModel} options={(V.diffusion.models as string[]).map((m) => ({ v: m, l: modelLabel(cfg, m) }))} />
          <div className="field" style={{ marginBottom: 0, minWidth: 130 }}><label htmlFor="vk">k = {k}</label><input id="vk" className="range" type="range" min={2} max={V.live.visual_max_k} value={k} onChange={(e) => setK(+e.target.value)} /></div>
          <div className="field" style={{ marginBottom: 0, minWidth: 130 }}><label htmlFor="vb">β = {beta}%</label><input id="vb" className="range" type="range" min={1} max={Math.round(V.live.beta_max * 100)} value={beta} onChange={(e) => setBeta(+e.target.value)} /></div>
          <Seg label="Chế độ" value={mode} onChange={setMode} options={MODES} />
        </div>
      </div>
      {mode === 'seeds' && <SeedsMode {...common} />}
      {mode === 'cascade' && <CascadeMode {...common} />}
      {mode === 'celf' && <CelfMode {...common} />}
      {mode === 'rr' && <RRMode {...common} />}
    </>
  )
}
