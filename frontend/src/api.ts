import { useEffect, useState } from 'react'

export type Row = Record<string, number | string | null>

export async function jget<T>(path: string): Promise<T> {
  const r = await fetch(`/api${path}`)
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `HTTP ${r.status}`)
  return r.json()
}
export async function jpost<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `HTTP ${r.status}`)
  return r.json()
}

/* ───── backend status and configuration (src/config.py is the single source) ───── */
export interface CfgItem { key: string; field: string; label: string; desc: string; used_in: string; unit: string; value: unknown; default: unknown; source: string; env: string; lo: number | null; hi: number | null; affects_results: boolean }
export interface CfgGroup { name: string; title: string; items: CfgItem[] }
export interface CfgDataset { key: string; label: string; kind: string; min_frac: number; live_max_n: number }
export interface CfgMethod { key: string; label: string; stored: string; group: string; kind: string; color: string; uses_rr: boolean; needs_check: boolean; live: boolean; viz: boolean; compare: boolean; highlight: boolean; reference: boolean; tag: string }
export interface CfgPreset { key: string; label: string; dataset: string; model: string; k: number; methods: string[]; reps: number; beta: number }
export interface Config {
  groups: CfgGroup[]; datasets: CfgDataset[]; methods: CfgMethod[]; presets: CfgPreset[]; fingerprint: string
  values: { [group: string]: { [field: string]: any } }   // eslint-disable-line @typescript-eslint/no-explicit-any
  batch_snapshot?: { fingerprint: string; saved: string; note: string; values: Record<string, Record<string, unknown>> }
}

let CURRENT: Config | null = null
/** Value of one parameter, e.g. cv('live', 'max_k', 50); the fallback is only used before the config has loaded. */
export function cv<T>(group: string, field: string, fallback: T): T {
  return (CURRENT?.values?.[group]?.[field] as T | undefined) ?? fallback
}

export type BackendState = 'checking' | 'up' | 'down'
export function useBackend() {
  const [cfg, setCfg] = useState<Config | null>(null)
  const [state, setState] = useState<BackendState>('checking')
  useEffect(() => {
    let alive = true
    const load = () =>
      jget<Config>('/config')
        .then((c) => { if (!alive) return; CURRENT = c; setCfg((old) => (old?.fingerprint === c.fingerprint && old.batch_snapshot?.fingerprint === c.batch_snapshot?.fingerprint ? old : c)); setState('up') })
        .catch(() => alive && setState('down'))
    load()
    const id = setInterval(load, 10000)
    return () => { alive = false; clearInterval(id) }
  }, [])
  return { cfg, state }
}

/* ───── generic cached GET ───── */
const cache = new Map<string, Promise<unknown>>()
export function useGet<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    if (!path) return
    let alive = true
    setError(null)
    let p = cache.get(path) as Promise<T> | undefined
    if (!p) { p = jget<T>(path); cache.set(path, p); p.catch(() => cache.delete(path)) }
    p.then((d) => alive && setData(d)).catch((e) => alive && setError(String(e.message ?? e)))
    return () => { alive = false }
  }, [path])
  return { data: path ? data : null, error, loading: !!path && !data && !error }
}

/* ───── stored experiment results (results/*.csv) ───── */
export function useCsv(name: string) {
  const { data, error, loading } = useGet<{ columns: string[]; rows: (number | string | null)[][] }>(`/results/${name}`)
  const [rows, setRows] = useState<Row[] | null>(null)
  useEffect(() => {
    if (!data) return
    setRows(data.rows.map((r) => Object.fromEntries(data.columns.map((c, i) => [c, r[i]]))))
  }, [data])
  return { rows, error, loading: loading || (!!data && !rows) }
}

/* ───── statistics helpers ───── */
const T975: Record<number, number> = { 1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 14: 2.145, 19: 2.093, 29: 2.045 }
const t975 = (df: number) => T975[df] ?? (df < 30 ? T975[Object.keys(T975).map(Number).filter((k) => k <= df).pop() ?? 1] : 1.96)

export function meanCi(xs: number[]) {
  const n = xs.length
  if (!n) return { mean: NaN, ci: 0, n: 0 }
  const mean = xs.reduce((a, b) => a + b, 0) / n
  if (n < 2) return { mean, ci: 0, n }
  const sd = Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1))
  return { mean, ci: (t975(n - 1) * sd) / Math.sqrt(n), n }
}

export function groupBy<T>(rows: T[], key: (r: T) => string) {
  const m = new Map<string, T[]>()
  for (const r of rows) {
    const k = key(r)
    const a = m.get(k)
    if (a) a.push(r); else m.set(k, [r])
  }
  return m
}

export const num = (x: unknown) => (typeof x === 'number' ? x : x == null ? NaN : Number(x))

export function downloadText(name: string, text: string, type = 'text/csv') {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = name
  a.click()
  URL.revokeObjectURL(a.href)
}

export function downloadSvg(el: SVGSVGElement | null, name: string) {
  if (!el) return
  const clone = el.cloneNode(true) as SVGSVGElement
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  const css = getComputedStyle(document.documentElement)
  let s = new XMLSerializer().serializeToString(clone)
  s = s.replace(/var\((--[\w-]+)\)/g, (_, v) => css.getPropertyValue(v).trim() || '#000')
  s = s.replace('<svg', '<svg style="font-family:Inter,sans-serif"')
  downloadText(name, s, 'image/svg+xml')
}
