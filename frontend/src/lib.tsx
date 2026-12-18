import { useEffect, useRef, useState, type ReactNode } from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'

export function M({ t, block = false }: { t: string; block?: boolean }) {
  const html = katex.renderToString(t, { displayMode: block, throwOnError: false, strict: false })
  return <span dangerouslySetInnerHTML={{ __html: html }} />
}

export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [w, setW] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, w] as const
}

export function PageHead({ eyebrow, title, lead, right }: { eyebrow: string; title: string; lead?: ReactNode; right?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        {lead && <p>{lead}</p>}
      </div>
      {right}
    </div>
  )
}

export function Seg<T extends string | number>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: { v: T; l: string }[]
  onChange: (v: T) => void
  label: string
}) {
  return (
    <div className="ctl">
      <span className="lbl">{label}</span>
      <div className="seg" role="group" aria-label={label}>
        {options.map((o) => (
          <button key={String(o.v)} aria-pressed={o.v === value} onClick={() => onChange(o.v)}>
            {o.l}
          </button>
        ))}
      </div>
    </div>
  )
}

/** 'ic' / 'wc' are two edge-probability settings of the same Independent Cascade model, not two models. */
export const modelTag = (m: string, pIc: number | string = 0.01) => (m === 'wc' ? 'IC-WC' : `IC-${pIc}`)

export const fmt = (x: number, d = 1) =>
  x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })
