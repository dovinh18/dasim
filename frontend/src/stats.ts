import { useMemo } from 'react'
import { useCsv, meanCi, groupBy, num, type Config, type Row } from './api'

// Filled by applyConfig() from /api/config (src/config.py); mutated in place so existing imports stay valid.
export const DS_LABEL: Record<string, string> = {}
export const DS_ORDER: string[] = []
export const METHOD_ORDER: string[] = []
export const METHOD_COLOR: Record<string, string> = {}
/** Stored (CSV) names of the methods flagged in config: reference (pure IM), highlight (the proposed method), compare (default chart set). */
export const FLAGS = { reference: '', highlight: '', compare: [] as string[], k: [] as number[] }
export function applyConfig(c: Config) {
  for (const k of Object.keys(DS_LABEL)) delete DS_LABEL[k]
  for (const k of Object.keys(METHOD_COLOR)) delete METHOD_COLOR[k]
  DS_ORDER.length = 0
  METHOD_ORDER.length = 0
  for (const d of c.datasets) { DS_LABEL[d.key] = d.label; DS_ORDER.push(d.key) }
  for (const m of c.methods) { METHOD_COLOR[m.stored] = m.color; METHOD_ORDER.push(m.stored) }
  FLAGS.reference = c.methods.find((m) => m.reference)?.stored ?? ''
  FLAGS.highlight = c.methods.find((m) => m.highlight)?.stored ?? ''
  FLAGS.compare = c.methods.filter((m) => m.compare).map((m) => m.stored)
  FLAGS.k = [...(c.values.experiment.k_list as number[])]
}
export const methodShort = (m: string) => m.replace(' (ours)', '').replace(" (Rahm.'21)", '').replace(" (Tsang'19)", '')

export const MAIN_COLS = [
  { key: 'spread', label: 'Spread', d: 1 },
  { key: 'loss', label: 'Spread mất (%)', d: 1 },
  { key: 'reached_spread', label: '# CĐ lan truyền', d: 1 },
  { key: 'reached_any', label: '# CĐ ≥1 nút', d: 1 },
  { key: 'reached', label: '# CĐ ≥5%', d: 1 },
  { key: 'p10_cov', label: 'Độ phủ p10', d: 3 },
  { key: 'min_cov', label: 'Độ phủ min', d: 3 },
  { key: 'jain', label: 'Jain', d: 3 },
  { key: 'overlap', label: 'Trùng lặp', d: 3 },
  { key: 'seed_comms', label: '# CĐ có seed', d: 1 },
  { key: 'lam', label: 'λ̂', d: 2 },
  { key: 'time_total', label: 'Thời gian (s)', d: 2 },
] as const
export type MainKey = (typeof MAIN_COLS)[number]['key']

export interface Cell { mean: number; ci: number; n: number }
export type Agg = Record<string, Record<string, Record<number, Record<string, Cell>>>>   // dataset → method → k → col → cell

/** Aggregate main_<model>.csv: mean and 95% CI over the independent repeats. Spread loss is relative to CELF-IM. */
export function useMainAgg(model: 'wc' | 'ic') {
  const { rows, loading, error } = useCsv(`main_${model}`)
  const agg = useMemo<Agg | null>(() => {
    if (!rows) return null
    const out: Agg = {}
    const cols = ['spread', 'reached', 'reached_any', 'reached_spread', 'min_cov', 'p10_cov', 'mean_cov', 'jain', 'overlap', 'seed_comms', 'lam', 'time_total', 'time_select', 'evals', 'div_log']
    for (const [key, rs] of groupBy(rows, (r) => `${r.dataset}|${r.method}|${r.k}`)) {
      const [ds, method, k] = key.split('|')
      const cell: Record<string, Cell> = {}
      for (const c of cols) {
        const v = rs.map((r) => num(r[c])).filter((x) => !Number.isNaN(x))
        if (v.length) cell[c] = meanCi(v)
      }
      ;((out[ds] ??= {})[method] ??= {})[Number(k)] = cell
    }
    for (const ds of Object.keys(out)) for (const m of Object.keys(out[ds])) for (const k of Object.keys(out[ds][m])) {
      const base = out[ds][FLAGS.reference]?.[Number(k)]?.spread?.mean
      const me = out[ds][m][Number(k)]
      if (base && me.spread) me.loss = { mean: Math.max(0, (1 - me.spread.mean / base) * 100), ci: 0, n: me.spread.n }
    }
    return out
  }, [rows])
  return { agg, loading, error, rows: rows as Row[] | null }
}

/** Headline numbers recomputed from the stored result files (never typed by hand). */
export interface Claims { certN: number; certMin: number; certMedian: number; risSpeedup: [number, number]; celfEvals: [number, number]; reuse: [number, number]; ready: boolean }
export function useClaims(): Claims {
  const ci = useCsv('certificate_ic'), cw = useCsv('certificate_wc'), rt = useCsv('runtime'), ru = useCsv('reuse_timing')
  return useMemo(() => {
    const empty: Claims = { certN: 0, certMin: NaN, certMedian: NaN, risSpeedup: [NaN, NaN], celfEvals: [NaN, NaN], reuse: [NaN, NaN], ready: false }
    if (!ci.rows || !cw.rows || !rt.rows || !ru.rows) return empty
    const r = [...ci.rows, ...cw.rows].map((x) => num(x.cert_ratio)).filter((x) => !Number.isNaN(x)).sort((a, b) => a - b)
    const by = (m: string, d: unknown, k: unknown, o: unknown) => rt.rows!.find((x) => x.method === m && x.dataset === d && x.k === k && x.objective === o)
    const ris: number[] = [], ev: number[] = []
    for (const x of rt.rows.filter((y) => y.method === 'Greedy-MC')) {
      const c = by('CELF-RIS', x.dataset, x.k, x.objective)
      if (c) ris.push(num(x.time) / num(c.time))
    }
    for (const g of ['MC', 'RIS']) for (const x of rt.rows.filter((y) => y.method === `Greedy-${g}`)) {
      const c = by(`CELF-${g}`, x.dataset, x.k, x.objective)
      if (c && num(c.evals) > 0) ev.push(num(x.evals) / num(c.evals))
    }
    const sp = ru.rows.map((x) => num(x.speedup))
    const rng = (a: number[]): [number, number] => (a.length ? [Math.min(...a), Math.max(...a)] : [NaN, NaN])
    return { certN: r.length, certMin: r[0], certMedian: r[Math.floor(r.length / 2)], risSpeedup: rng(ris), celfEvals: rng(ev), reuse: rng(sp), ready: true }
  }, [ci.rows, cw.rows, rt.rows, ru.rows])
}
