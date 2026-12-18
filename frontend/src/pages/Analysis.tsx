import { useMemo, useState } from 'react'
import { useCsv, groupBy, meanCi, num, cv, type Row } from '../api'
import { PageHead, Seg, fmt, modelTag } from '../lib'
import { DS_LABEL, DS_ORDER } from '../stats'

/** Datasets that actually appear in a result file, in the configured order; `ds` falls back to the first one. */
function useDs(csv: string, want: string) {
  const { rows } = useCsv(csv)
  const present = rows ? DS_ORDER.filter((d) => rows.some((r) => r.dataset === d)) : DS_ORDER
  return { present, ds: present.includes(want) ? want : present[0] ?? want }
}
const KSEL = () => cv<number[]>('experiment', 'tradeoff_k', [20, 50])
import { LineChart, BarChart, Scatter, type Series } from '../charts/Base'

const TABS = [
  { v: 'pareto', l: 'Pareto' }, { v: 'budget', l: 'Ngân sách β' }, { v: 'norm', l: 'Chuẩn hóa λ' }, { v: 'sens', l: 'Độ nhạy ε, τ' },
  { v: 'cert', l: 'Chứng nhận' }, { v: 'time', l: 'Thời gian' }, { v: 'robust', l: 'Robustness' }, { v: 'when', l: 'Khi nào có lợi' },
]
const FAM: Record<string, { label: string; color: string; dash?: string; bold?: boolean }> = {
  log: { label: 'DA-log (đề xuất)', color: 'var(--c-dalog)', bold: true }, linear: { label: 'CC-DIM (tuyến tính)', color: 'var(--c-cc)' }, sat: { label: 'DA-sat', color: 'var(--c-sat)' },
  'log-raw': { label: 'DA-log, chuẩn hóa σ/n', color: 'var(--c-dalog)', dash: '4 4' }, welfare: { label: 'Welfare-α', color: 'var(--c-welfare)' }, maximin: { label: 'Maximin', color: 'var(--c-maximin)' },
}
const BFAM: Record<string, { label: string; color: string; bold?: boolean }> = {
  'CELF-IM': { label: 'CELF-IM', color: 'var(--c-im)' }, 'CC-DIM-linear': { label: 'CC-DIM', color: 'var(--c-cc)' }, 'DA-log (ours)': { label: 'DA-log', color: 'var(--c-dalog)', bold: true },
  'DA-sat (ours)': { label: 'DA-sat', color: 'var(--c-sat)' }, "Welfare (Rahm.'21)": { label: 'Welfare-α', color: 'var(--c-welfare)' }, "Maximin (Tsang'19)": { label: 'Maximin', color: 'var(--c-maximin)' }, 'Comm-Quota': { label: 'Comm-Quota', color: '#7a8a3a' },
}
const METRICS = [
  { v: 'reached_any', l: '# CĐ ≥1 nút', d: 1 }, { v: 'reached_spread', l: '# CĐ lan truyền', d: 1 }, { v: 'jain', l: 'Jain', d: 3 }, { v: 'min_cov', l: 'Độ phủ min', d: 3 }, { v: 'p10_cov', l: 'Độ phủ p10', d: 3 },
]

function Loading() { return <p className="dim">Đang tải dữ liệu từ backend…</p> }

function Controls({ model, setModel, ds, setDs, k, setK, dsList = DS_ORDER }: { model: 'ic' | 'wc'; setModel: (m: 'ic' | 'wc') => void; ds: string; setDs: (d: string) => void; k?: number; setK?: (k: number) => void; dsList?: string[] }) {
  return (
    <div className="card" style={{ marginBottom: 20 }}><div className="controls" style={{ marginBottom: 0 }}>
      <Seg label="Xác suất cạnh (IC)" value={model} onChange={setModel} options={[{ v: 'ic', l: 'IC-0.01' }, { v: 'wc', l: 'IC-WC' }]} />
      <Seg label="Mạng" value={ds} onChange={setDs} options={dsList.map((v) => ({ v, l: DS_LABEL[v] }))} />
      {k != null && setK && <Seg label="k" value={k} onChange={setK} options={KSEL().map((v) => ({ v, l: String(v) }))} />}
    </div></div>
  )
}

/* ───── Pareto & normalisation (tradeoff_*.csv) ───── */
function useTradeoff(model: 'ic' | 'wc', ds: string, k: number) {
  const { rows } = useCsv(`tradeoff_${model}`)
  return useMemo<(Row & { loss: number })[] | null>(() => {
    if (!rows) return null
    const sel = rows.filter((r) => r.dataset === ds && r.k === k)
    const ref = Math.max(...sel.map((r) => num(r.spread)))
    return sel.map((r) => Object.assign({}, r, { loss: (1 - num(r.spread) / ref) * 100 }))
  }, [rows, ds, k])
}
function Pareto() {
  const [model, setModel] = useState<'ic' | 'wc'>('ic'), [dsW, setDs] = useState(DS_ORDER[3] ?? DS_ORDER[0]), [k, setK] = useState(Math.max(...KSEL())), [metric, setMetric] = useState('reached_any')
  const { present, ds } = useDs(`tradeoff_${model}`, dsW)
  const data = useTradeoff(model, ds, k)
  const md = METRICS.find((m) => m.v === metric)!
  const series: Series[] = data ? Object.keys(FAM).filter((f) => data.some((r) => r.family === f)).map((f) => ({
    name: FAM[f].label, color: FAM[f].color, dash: FAM[f].dash, bold: FAM[f].bold,
    pts: data.filter((r) => r.family === f).sort((a, b) => num(a.param) - num(b.param)).map((r) => ({ x: r.loss as number, y: num(r[metric]), tip: `${f === 'welfare' ? 'α' : 'λ'} = ${r.param} · spread −${fmt(r.loss as number, 1)}% · ${fmt(num(r[metric]), md.d)}` })),
  })) : []
  return (
    <>
      <Controls model={model} setModel={setModel} ds={ds} setDs={setDs} k={k} setK={setK} dsList={present} />
      <div className="card" style={{ marginBottom: 20 }}><Seg label="Trục tung" value={metric} onChange={setMetric} options={METRICS.map((m) => ({ v: m.v, l: m.l }))} /></div>
      {!data ? <Loading /> : <LineChart title={`Đường biên Pareto — ${DS_LABEL[ds]}, ${modelTag(model)}, k = ${k}`} sub="Mỗi họ quét qua tham số riêng (λ hoặc α). Góc trên-trái là lý tưởng. Spread mất so với spread lớn nhất trên lưới."
        series={series} xLabel="Spread bị mất (%)" yLabel={md.l} xFmt={(v) => `${v}%`} yFmt={(v) => fmt(v, md.d)} height={430} hiddenInit={['DA-log, chuẩn hóa σ/n']} />}
    </>
  )
}
function Norm() {
  const [model, setModel] = useState<'ic' | 'wc'>('ic'), [dsW, setDs] = useState(DS_ORDER[DS_ORDER.length - 1]), [k, setK] = useState(Math.max(...KSEL()))
  const { present, ds } = useDs(`tradeoff_${model}`, dsW)
  const data = useTradeoff(model, ds, k)
  const series: Series[] = data ? ['log', 'log-raw', 'linear'].map((f) => ({
    name: FAM[f].label, color: FAM[f].color, dash: FAM[f].dash, bold: FAM[f].bold,
    pts: data.filter((r) => r.family === f).sort((a, b) => num(a.param) - num(b.param)).map((r) => ({ x: num(r.param), y: r.loss as number, tip: `λ = ${r.param}: spread −${fmt(r.loss as number, 1)}%` })),
  })) : []
  return (
    <>
      <Controls model={model} setModel={setModel} ds={ds} setDs={setDs} k={k} setK={setK} dsList={present} />
      {!data ? <Loading /> : <LineChart title="Spread bị mất theo λ: chuẩn hóa scale-free so với σ/n" sub="Với σ/n dưới IC-0.01 (spread ≈ 1% số nút) chỉ cần λ nhỏ đã mất nhiều spread; chuẩn hóa mới giữ λ có cùng ý nghĩa trên mọi mạng."
        series={series} xLabel="λ" yLabel="Spread bị mất (%)" xFmt={(v) => fmt(v, 1)} yFmt={(v) => `${fmt(v, 0)}%`} height={400} />}
    </>
  )
}

/* ───── budget (budget_*.csv) ───── */
function Budget() {
  const [model, setModel] = useState<'ic' | 'wc'>('ic'), [dsW, setDs] = useState(DS_ORDER[3] ?? DS_ORDER[0]), [k, setK] = useState(Math.max(...KSEL())), [metric, setMetric] = useState('reached_any')
  const { rows } = useCsv(`budget_${model}`)
  const { present, ds } = useDs(`budget_${model}`, dsW)
  const md = METRICS.find((m) => m.v === metric)!
  const series: Series[] = useMemo(() => {
    if (!rows) return []
    const sel = rows.filter((r) => r.dataset === ds && r.k === k)
    return Object.keys(BFAM).filter((f) => sel.some((r) => r.family === f)).map((f) => {
      const rs = sel.filter((r) => r.family === f)
      const byBeta = groupBy(rs, (r) => String(r.beta ?? 'x'))
      const base = [...byBeta.entries()].sort((a, b) => num(a[0]) - num(b[0]))
      return {
        name: BFAM[f].label, color: BFAM[f].color, bold: BFAM[f].bold,
        pts: base.map(([b, rr]) => { const s = meanCi(rr.map((r) => num(r[metric]))); return { x: b === 'x' ? 0 : num(b) * 100, y: s.mean, lo: s.mean - s.ci, hi: s.mean + s.ci, tip: `β = ${b === 'x' ? '—' : fmt(num(b) * 100, 0) + '%'}: ${fmt(s.mean, md.d)} ± ${fmt(s.ci, md.d)}` } }),
      }
    }).filter((s) => s.pts.length)
  }, [rows, ds, k, metric, md.d])
  const flat = series.map((s) => s.pts.length === 1 ? { ...s, pts: cv<number[]>('lambda', 'beta_choices', [0.05]).map((b) => Math.round(b * 100)).map((x) => ({ ...s.pts[0], x, tip: `${s.name}: ${fmt(s.pts[0].y, md.d)} (không phụ thuộc β)` })), dash: '5 4', marker: false } : s)
  return (
    <>
      <Controls model={model} setModel={setModel} ds={ds} setDs={setDs} k={k} setK={setK} dsList={present} />
      <div className="card" style={{ marginBottom: 20 }}><Seg label="Trục tung" value={metric} onChange={setMetric} options={METRICS.map((m) => ({ v: m.v, l: m.l }))} /></div>
      {!rows ? <Loading /> : <LineChart title={`So sánh ở cùng ngân sách spread β — ${DS_LABEL[ds]}, ${modelTag(model)}, k = ${k}`} sub="Mỗi họ chọn tham số thiên về đa dạng nhất mà vẫn mất ≤ β spread (đo trên mẫu kiểm tra). Dải = CI 95%; đường nét đứt: phương pháp không có tham số."
        series={flat} xLabel="Ngân sách β (spread được phép mất, %)" yLabel={md.l} xFmt={(v) => `${v}%`} yFmt={(v) => fmt(v, md.d)} height={410} />}
    </>
  )
}

/* ───── sensitivity (sensitivity_*.csv) ───── */
function Sens() {
  const [model, setModel] = useState<'ic' | 'wc'>('wc'), [dsW, setDs] = useState(DS_ORDER[3] ?? DS_ORDER[0]), [metric, setMetric] = useState('p10_cov')
  const { rows } = useCsv(`sensitivity_${model}`)
  const { present, ds } = useDs(`sensitivity_${model}`, dsW)
  const lamSide = cv('lambda', 'lambda_side', 0.5), kSens = cv('experiment', 'sensitivity_k', 50)
  const md = METRICS.find((m) => m.v === metric)!
  const mk = (par: 'eps' | 'tau', h: string, name: string, color: string): Series => {
    const rs = (rows ?? []).filter((r) => r.dataset === ds && r.param === par && r.h === h)
    const g = groupBy(rs, (r) => String(r.value))
    return { name, color, bold: true, pts: [...g.entries()].sort((a, b) => num(a[0]) - num(b[0])).map(([v, rr]) => { const s = meanCi(rr.map((r) => num(r[metric]))); return { x: Math.log10(num(v)), y: s.mean, lo: s.mean - s.ci, hi: s.mean + s.ci, tip: `${par} = ${v}: ${fmt(s.mean, md.d)} ± ${fmt(s.ci, md.d)}` } }) }
  }
  return (
    <>
      <Controls model={model} setModel={setModel} ds={ds} setDs={setDs} dsList={present} />
      <div className="card" style={{ marginBottom: 20 }}><Seg label="Trục tung" value={metric} onChange={setMetric} options={METRICS.map((m) => ({ v: m.v, l: m.l }))} /></div>
      {!rows ? <Loading /> : (
        <div className="row2">
          <LineChart title={`Độ nhạy theo ε (h = log), λ = ${lamSide}, k = ${kSens}`} sub={`DA-log bền với ε: mặc định ε = ${cv('objective', 'eps', 0.01)}`} series={[mk('eps', 'log', 'DA-log', 'var(--c-dalog)')]} xLabel="ε (thang log10)" yLabel={md.l} xFmt={(v) => `10^${Math.round(v * 10) / 10}`} yFmt={(v) => fmt(v, md.d)} legend={false} />
          <LineChart title={`Độ nhạy theo τ (h = sat), λ = ${lamSide}, k = ${kSens}`} sub="DA-sat nhạy với τ: τ phải nhỏ hơn độ phủ đạt được, nếu không h suy biến thành tuyến tính" series={[mk('tau', 'sat', 'DA-sat', 'var(--c-sat)')]} xLabel="τ (thang log10)" yLabel={md.l} xFmt={(v) => `10^${Math.round(v * 10) / 10}`} yFmt={(v) => fmt(v, md.d)} legend={false} />
        </div>
      )}
    </>
  )
}

/* ───── certificate ───── */
function Cert() {
  const ic = useCsv('certificate_ic'), wc = useCsv('certificate_wc')
  const all: Row[] = useMemo(() => [...(ic.rows ?? []), ...(wc.rows ?? [])], [ic.rows, wc.rows])
  if (!ic.rows || !wc.rows) return <Loading />
  const ratios = all.map((r) => num(r.cert_ratio)).sort((a, b) => a - b)
  const med = ratios[Math.floor(ratios.length / 2)]
  const byKey = groupBy(all, (r) => `${r.dataset}|${r.model}`)
  const bars = [...byKey.entries()].map(([key, rs]) => { const [d, m] = key.split('|'); const s = meanCi(rs.map((r) => num(r.cert_ratio))); return { label: `${DS_LABEL[d]} · ${modelTag(m)}`, value: s.mean, ci: s.ci, color: s.mean < 0.88 ? 'var(--warn)' : 'var(--c-dalog)' } }).sort((a, b) => a.value - b.value)
  const byMethod = groupBy(all, (r) => String(r.method))
  const hist = Array.from({ length: 10 }, (_, i) => ({ lo: 0.75 + i * 0.025, n: 0 }))
  for (const r of ratios) hist[Math.min(9, Math.max(0, Math.floor((r - 0.75) / 0.025)))].n++
  return (
    <>
      <div className="kpis">
        <div className="stat"><div className="v">{ratios.length}</div><div className="l">chứng nhận (IC + WC)</div></div>
        <div className="stat"><div className="v">{fmt(ratios[0], 3)}</div><div className="l">tỷ số ρ nhỏ nhất</div></div>
        <div className="stat"><div className="v">{fmt(med, 3)}</div><div className="l">trung vị</div></div>
        <div className="stat"><div className="v">0.632</div><div className="l">cận lý thuyết 1 − 1/e</div></div>
        {[...byMethod.entries()].map(([m, rs]) => <div className="stat" key={m}><div className="v">{fmt(meanCi(rs.map((r) => num(r.cert_ratio))).mean, 3)}</div><div className="l">trung bình: {m.replace(' (ours)', '')}</div></div>)}
      </div>
      <div className="row2">
        <BarChart title="Tỷ số chứng nhận trung bình theo mạng và cách gán xác suất" sub="F(S) ≥ ρ·OPT, tin cậy ≥ 95%; thấp nhất trên Epinions (IC-0.01) vì độ phủ mỗi cộng đồng chỉ ~0.1–1%" bars={bars} xLabel="ρ" domain={[0.5, 1]} xFmt={(v) => fmt(v, 2)} refLines={[{ v: 0.632, label: '1−1/e' }]} />
        <BarChart title="Phân phối tỷ số ρ" sub="Số chứng nhận trong mỗi khoảng" bars={hist.map((h) => ({ label: `${fmt(h.lo, 3)}–${fmt(h.lo + 0.025, 3)}`, value: h.n, color: 'var(--c-welfare)' }))} xLabel="Số chứng nhận" xFmt={(v) => fmt(v, 0)} />
      </div>
      <p className="note">Cận gồm: tiếp tuyến của hàm lõm h, đối ngẫu LP cho hàm phủ, và mẫu đánh giá độc lập (θ_eval). Cài đặt đã kiểm tra bằng vét cạn trên NetScience (<code>experiments/verify_certificate.py</code>).</p>
    </>
  )
}

/* ───── time ───── */
function Time() {
  const rt = useCsv('runtime'), ru = useCsv('reuse_timing')
  if (!rt.rows || !ru.rows) return <Loading />
  const rows = rt.rows
  const ds = DS_ORDER.filter((d) => rows.some((r) => r.dataset === d))
  return (
    <>
      <div className="row2">
        {ds.map((d) => {
          const rs = rows.filter((r) => r.dataset === d && r.objective === 'IM')
          const kk = Math.max(...rs.map((r) => num(r.k)))
          return <BarChart key={d} title={`Thời gian chọn seed — ${DS_LABEL[d]}, k = ${kk}, IM thuần`} sub="Thang tuyến tính (giây); Greedy-MC chậm hơn CELF-RIS hàng trăm lần"
            bars={rs.filter((r) => r.k === kk).map((r) => ({ label: String(r.method), value: num(r.time), color: String(r.method).includes('RIS') ? 'var(--c-dalog)' : 'var(--c-im)', note: `s · ${fmt(num(r.evals), 0)} evals` }))} xLabel="Giây" xFmt={(v) => fmt(v, 1)} />
        })}
      </div>
      <div className="card" style={{ marginTop: 20 }}>
        <h2>Tất cả phép đo thời gian (runtime.csv)</h2>
        <div className="table-wrap" style={{ marginTop: 10 }}><table className="t sm">
          <thead><tr><th className="l">Mạng</th><th>k</th><th className="l">Mục tiêu</th><th className="l">Phương pháp</th><th>Thời gian (s)</th><th>Số lần đánh giá</th><th>F</th><th>Spread</th><th>#CĐ ≥1</th></tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}><td className="l">{DS_LABEL[String(r.dataset)]}</td><td>{r.k}</td><td className="l">{r.objective}</td><td className="l">{r.method}</td><td>{fmt(num(r.time), 2)}</td><td>{fmt(num(r.evals), 0)}</td><td>{fmt(num(r.F), 3)}</td><td>{fmt(num(r.spread), 1)}</td><td>{r.reached_any}</td></tr>)}</tbody></table></div>
      </div>
      <div className="card" style={{ marginTop: 20 }}>
        <h2>Dùng lại một mẫu RIS cho cả lưới λ ({cv('experiment', 'reuse_lambdas_n', 11)} giá trị λ, k = {cv('experiment', 'reuse_k', 50)})</h2>
        <div className="table-wrap" style={{ marginTop: 10 }}><table className="t sm">
          <thead><tr><th className="l">Mạng</th><th>θ</th><th>Sinh mẫu (s)</th><th>Chọn seed (s)</th><th>Dùng lại (s)</th><th>Chạy riêng (s)</th><th>Tăng tốc</th></tr></thead>
          <tbody>{ru.rows.map((r, i) => <tr key={i}><td className="l">{DS_LABEL[String(r.dataset)]}</td><td>{fmt(num(r.theta), 0)}</td><td>{fmt(num(r.gen_time), 2)}</td><td>{fmt(num(r.select_time), 2)}</td><td>{fmt(num(r.t_reuse), 2)}</td><td>{fmt(num(r.t_naive), 2)}</td><td className="hi">{fmt(num(r.speedup), 1)}×</td></tr>)}</tbody></table></div>
      </div>
    </>
  )
}

/* ───── robustness ───── */
function Robust() {
  const { rows } = useCsv('robustness'), parts = useCsv('robustness_partitions')
  if (!rows || !parts.rows) return <Loading />
  const kmax = Math.max(...rows.map((r) => num(r.k)))
  const sel = rows.filter((r) => r.k === kmax)
  const g = groupBy(sel, (r) => `${r.method}|${r.partition}|${r.resolution ?? ''}`)
  const bars = [...g.entries()].map(([key, rs]) => {
    const [m, p, res] = key.split('|')
    const s = meanCi(rs.map((r) => num(r.min_cov)))
    return { label: `${m} · ${p === '-' ? 'không dùng cộng đồng' : p}${res && res !== 'null' && p === 'louvain' ? ` γ=${res}` : ''}`, value: s.mean, ci: s.ci, color: p.includes('truth') ? 'var(--good)' : m === 'DA-log' ? 'var(--c-dalog)' : 'var(--c-im)' }
  }).sort((a, b) => a.value - b.value)
  return (
    <div className="row2">
      <BarChart title={`Độ phủ phòng ban yếu nhất (42 phòng ban thật), k = ${kmax}`} sub="email-Eu-core, WC: tối ưu theo Louvain rồi đánh giá trên nhãn thật. Chỉ nhãn thật mới cải thiện đáng kể."
        bars={bars} xLabel="min σ_j/|C_j| trên 42 phòng ban" xFmt={(v) => fmt(v, 2)} />
      <div className="card"><h2>Các phân hoạch Louvain đã thử</h2>
        <p className="sub">J = số cộng đồng, NMI = độ tương đồng với 42 phòng ban thật</p>
        <div className="table-wrap"><table className="t sm"><thead><tr><th>γ</th><th>Seed</th><th>J</th><th>NMI</th></tr></thead>
          <tbody>{parts.rows.map((r, i) => <tr key={i}><td>{r.resolution}</td><td>{r.seed}</td><td>{r.J}</td><td>{fmt(num(r.nmi), 3)}</td></tr>)}</tbody></table></div>
        <p className="note">Kết luận: tính đa dạng chỉ được bảo đảm với phân hoạch đưa vào tối ưu; Louvain không thay được nhóm mục tiêu thật.</p>
      </div>
    </div>
  )
}

/* ───── when diversity helps ───── */
/** Ranks with ties given their average rank (as scipy.stats.spearmanr does). */
function rank(a: number[]) {
  const idx = a.map((v, i) => [v, i]).sort((x, y) => x[0] - y[0]); const r = new Array<number>(a.length)
  for (let j = 0; j < idx.length;) {
    let e = j; while (e + 1 < idx.length && idx[e + 1][0] === idx[j][0]) e++
    for (let t = j; t <= e; t++) r[idx[t][1]] = (j + e) / 2 + 1
    j = e + 1
  }
  return r
}
function spearman(x: number[], y: number[]) { const a = rank(x), b = rank(y), n = x.length, ma = (n + 1) / 2; let s = 0, va = 0, vb = 0; for (let i = 0; i < n; i++) { s += (a[i] - ma) * (b[i] - ma); va += (a[i] - ma) ** 2; vb += (b[i] - ma) ** 2 } return s / Math.sqrt(va * vb) }
const PALETTE = ['var(--c-maximin)', 'var(--c-cc)', 'var(--c-im)', 'var(--c-dalog)', 'var(--c-welfare)', 'var(--c-sat)']
const dsColor = (d: string) => PALETTE[Math.max(0, DS_ORDER.indexOf(d)) % PALETTE.length]
function When() {
  const { rows } = useCsv('when_it_helps')
  const [y, setY] = useState<'d_reached_any' | 'spread_loss' | 'd_reached_spread'>('d_reached_any')
  if (!rows) return <Loading />
  const x = rows.map((r) => num(r.imbalance)), yy = rows.map((r) => num(r[y]))
  const rho = spearman(x, yy)
  const lbl = { d_reached_any: 'Δ cộng đồng chạm tới (≥ 1 nút)', d_reached_spread: 'Δ cộng đồng được lan truyền tới', spread_loss: 'Spread bị mất (%)' }[y]
  return (
    <>
      <div className="card" style={{ marginBottom: 20 }}><div className="controls" style={{ marginBottom: 0 }}>
        <Seg label="Trục tung" value={y} onChange={setY} options={[{ v: 'd_reached_any', l: 'Δ CĐ chạm tới' }, { v: 'd_reached_spread', l: 'Δ CĐ lan truyền' }, { v: 'spread_loss', l: 'Spread mất' }]} />
        <div className="ctl ctl-stat"><span className="lbl">Spearman r<sub>s</sub> (tính từ {rows.length} điểm)</span><b style={{ font: '600 22px var(--serif)', color: 'var(--accent)' }}>{rho >= 0 ? '+' : ''}{fmt(rho, 2)}</b></div>
      </div></div>
      <Scatter title="Độ lệch của IM thuần so với lợi ích của đa dạng hóa" sub="Mỗi chấm là một tổ hợp (cách gán xác suất, mạng, k); độ lệch = 1 − Jain(CELF-IM)" xLabel="Độ lệch của IM thuần" yLabel={lbl} height={400}
        groups={DS_ORDER.filter((d) => rows.some((r) => r.dataset === d)).map((d) => ({ name: DS_LABEL[d], color: dsColor(d), pts: rows.filter((r) => r.dataset === d).map((r) => ({ x: num(r.imbalance), y: num(r[y]), r: r.model === 'ic' ? 6.5 : 5, tip: `${modelTag(String(r.model))} · k = ${r.k} · lệch ${fmt(num(r.imbalance), 2)} · ${fmt(num(r[y]), 2)}` })) }))} />
      <p className="note">Diễn giải: IM thuần càng lệch thì đa dạng hóa càng có lợi, và càng tốn spread. Khi IM đã cân bằng (polblogs, Jain ≈ 0.99; email-Eu-core dưới WC), cả lợi ích lẫn chi phí đều gần 0.</p>
    </>
  )
}

export default function Analysis() {
  const [tab, setTab] = useState('pareto')
  return (
    <>
      <PageHead eyebrow="Phân tích" title="Phân tích chi tiết từ dữ liệu thô" lead={<>Mọi biểu đồ vẽ trực tiếp từ các tệp trong <code>results/</code> (không nhập tay). Mỗi biểu đồ có nút tải SVG để dùng trong báo cáo.</>} />
      <div style={{ marginBottom: 20, overflowX: 'auto' }}><Seg label="Nội dung" value={tab} onChange={setTab} options={TABS} /></div>
      {tab === 'pareto' && <Pareto />}
      {tab === 'budget' && <Budget />}
      {tab === 'norm' && <Norm />}
      {tab === 'sens' && <Sens />}
      {tab === 'cert' && <Cert />}
      {tab === 'time' && <Time />}
      {tab === 'robust' && <Robust />}
      {tab === 'when' && <When />}
    </>
  )
}
