import { useMemo, useState } from 'react'
import { Download } from 'lucide-react'
import { downloadText } from '../api'
import { PageHead, Seg, fmt, modelTag } from '../lib'
import { useMainAgg, MAIN_COLS, METHOD_ORDER, METHOD_COLOR, DS_LABEL, DS_ORDER, FLAGS, methodShort, type MainKey } from '../stats'
import { cv } from '../api'
import { LineChart } from '../charts/Base'

const LOWER_BETTER = new Set<MainKey>(['loss', 'overlap', 'time_total', 'lam', 'seed_comms'])

export default function Results() {
  const [model, setModel] = useState<'wc' | 'ic'>(cv<('wc' | 'ic')[]>('diffusion', 'models', ['ic'])[0])
  const KS = FLAGS.k
  const [ds, setDs] = useState(DS_ORDER[0])
  const [k, setK] = useState(Math.max(...KS))
  const [metric, setMetric] = useState<MainKey>('reached_any')
  const [sort, setSort] = useState<{ key: MainKey | 'name'; dir: 1 | -1 } | null>(null)
  const [shown, setShown] = useState<Set<MainKey>>(new Set(['spread', 'loss', 'reached_spread', 'reached_any', 'p10_cov', 'min_cov', 'jain', 'overlap', 'lam', 'time_total']))
  const [pick, setPick] = useState<Set<string>>(new Set(FLAGS.compare))
  const { agg, loading, error, rows } = useMainAgg(model)

  const methods = useMemo(() => (agg?.[ds] ? METHOD_ORDER.filter((m) => agg[ds][m]) : []), [agg, ds])
  const cols = MAIN_COLS.filter((c) => shown.has(c.key))
  const get = (m: string, c: MainKey, kk = k) => agg?.[ds]?.[m]?.[kk]?.[c]
  const ordered = useMemo(() => {
    if (!sort) return methods
    return [...methods].sort((a, b) => sort.key === 'name' ? sort.dir * a.localeCompare(b) : sort.dir * ((get(a, sort.key as MainKey)?.mean ?? -Infinity) - (get(b, sort.key as MainKey)?.mean ?? -Infinity)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [methods, sort, agg, k, ds])
  const best = (c: MainKey) => {
    const vals = methods.map((m) => get(m, c)?.mean).filter((v): v is number => v != null && !Number.isNaN(v))
    if (!vals.length) return NaN
    return LOWER_BETTER.has(c) ? Math.min(...vals) : Math.max(...vals)
  }
  const exportCsv = () => {
    const head = ['method', ...cols.flatMap((c) => [c.key, `${c.key}_ci95`])]
    const lines = [head.join(',')].concat(ordered.map((m) => [m, ...cols.flatMap((c) => { const x = get(m, c.key); return [x?.mean ?? '', x?.ci ?? ''] })].join(',')))
    downloadText(`main_${model}_${ds}_k${k}.csv`, lines.join('\n'))
  }
  const sortBy = (key: MainKey | 'name') => setSort((s) => (s?.key === key ? (s.dir === 1 ? { key, dir: -1 } : null) : { key, dir: -1 }))
  const mdef = MAIN_COLS.find((c) => c.key === metric)!

  return (
    <>
      <PageHead eyebrow="Kết quả" title="Bảng kết quả đầy đủ" lead={<>Đọc trực tiếp từ <code>results/main_{model}.csv</code> ({rows?.length.toLocaleString() ?? '…'} dòng): {METHOD_ORDER.length} phương pháp × {DS_ORDER.length} mạng × {KS.length} giá trị k × {cv('experiment', 'repeats', 10)} lần lặp độc lập. Mỗi ô là trung bình ± khoảng tin cậy 95%; ô in đậm xanh là tốt nhất trong cột.</>} />
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="controls" style={{ marginBottom: 0 }}>
          <Seg label="Xác suất cạnh (IC)" value={model} onChange={setModel} options={[{ v: 'ic', l: 'IC-0.01' }, { v: 'wc', l: 'IC-WC' }]} />
          <Seg label="Mạng" value={ds} onChange={setDs} options={DS_ORDER.map((v) => ({ v, l: DS_LABEL[v] }))} />
          <Seg label="Ngân sách k" value={k} onChange={setK} options={KS.map((v) => ({ v, l: String(v) }))} />
        </div>
      </div>
      {error && <div className="banner">Không đọc được kết quả: {error}. Hãy chạy backend (server/app.py).</div>}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-h"><div><h2>{DS_LABEL[ds]} · {modelTag(model)} · k = {k}</h2><p className="sub" style={{ margin: 0 }}>Bấm tiêu đề cột để sắp xếp. λ̂ là λ chọn theo β = 5% (DA-log b=10%: β = 10%).</p></div>
          <button className="btn sm" onClick={exportCsv}><Download size={13} /> CSV</button></div>
        <div className="pill-row" style={{ marginBottom: 12 }}>
          {MAIN_COLS.map((c) => <button key={c.key} className="btn sm" style={shown.has(c.key) ? { background: 'var(--accent-soft)', borderColor: 'var(--accent)', color: 'var(--accent)' } : undefined}
            onClick={() => setShown((s) => { const n = new Set(s); if (n.has(c.key)) n.delete(c.key); else n.add(c.key); return n })}>{c.label}</button>)}
        </div>
        {loading ? <p className="dim">Đang tải…</p> : (
          <div className="table-wrap"><table className="t sm">
            <thead><tr>
              <th className="l sortable" onClick={() => sortBy('name')}>Phương pháp</th>
              {cols.map((c) => <th key={c.key} className="sortable" style={c.key === 'lam' ? { textTransform: 'none' } : undefined} onClick={() => sortBy(c.key)}>{c.label}{sort?.key === c.key ? (sort.dir === 1 ? ' ↑' : ' ↓') : ''}</th>)}
            </tr></thead>
            <tbody>
              {ordered.map((m) => (
                <tr key={m} className={m === FLAGS.highlight ? 'hl' : ''}>
                  <td className="l"><span className="m"><i className="dot" style={{ background: METHOD_COLOR[m] }} />{m.replace(' (ours)', ' ★')}</span></td>
                  {cols.map((c) => { const x = get(m, c.key); const isBest = x && Math.abs(x.mean - best(c.key)) < 1e-9 && !['lam', 'seed_comms'].includes(c.key)
                    return <td key={c.key} className={isBest ? 'best' : ''}>{x ? <>{fmt(x.mean, c.d)}{x.ci > 0 && <span className="dim ci" style={{ fontWeight: 400 }}> ±{fmt(x.ci, c.d)}</span>}</> : '—'}</td> })}
                </tr>
              ))}
            </tbody>
          </table></div>
        )}
      </div>

      <div className="split-r">
        <LineChart title={`${mdef.label} theo ngân sách k — ${DS_LABEL[ds]}, ${modelTag(model)}`} sub="Dải mờ = khoảng tin cậy 95% trên các lần lặp"
          xLabel="k (số seed)" yLabel={mdef.label} xFmt={(v) => String(Math.round(v))} yFmt={(v) => fmt(v, mdef.d)} hiddenInit={[]}
          series={methods.filter((m) => pick.has(m)).map((m) => ({
            name: methodShort(m), color: METHOD_COLOR[m], bold: m === FLAGS.highlight, dash: m === FLAGS.reference ? '5 4' : undefined,
            pts: KS.filter((kk) => get(m, metric, kk)).map((kk) => { const x = get(m, metric, kk)!; return { x: kk, y: x.mean, lo: x.mean - x.ci, hi: x.mean + x.ci, tip: `k=${kk}: ${fmt(x.mean, mdef.d)} ± ${fmt(x.ci, mdef.d)}` } }),
          }))} />
        <div className="card">
          <h2>Tùy chọn biểu đồ</h2>
          <div className="field"><label htmlFor="mt">Chỉ số</label>
            <select id="mt" className="inp" value={metric} onChange={(e) => setMetric(e.target.value as MainKey)}>{MAIN_COLS.filter((c) => c.key !== 'lam').map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}</select></div>
          <div className="field"><span className="lbl">Phương pháp</span>
            {METHOD_ORDER.map((m) => <label className="chk" key={m}><input type="checkbox" checked={pick.has(m)} onChange={() => setPick((s) => { const n = new Set(s); if (n.has(m)) n.delete(m); else n.add(m); return n })} /><i className="dot" style={{ background: METHOD_COLOR[m] }} />{methodShort(m)}</label>)}</div>
        </div>
      </div>
    </>
  )
}
