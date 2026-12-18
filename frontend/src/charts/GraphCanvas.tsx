import { useEffect, useMemo, useRef, useState } from 'react'
import { packSiblings } from 'd3'
import { useWidth } from '../lib'

export interface GraphData { ids: number[]; comm: number[]; deg: number[]; x: number[]; y: number[]; edges: number[]; J?: number }
export interface NodeStyle { alpha?: number; ring?: 'seed' | 'new' | 'hl'; r?: number; color?: string }

/** Community pods: circles packed with d3.packSiblings, members on a Vogel spiral with hubs in the centre. */
export function podLayout(comm: number[], deg: number[]) {
  const N = comm.length
  const J = Math.max(-1, ...comm) + 1
  const members: number[][] = Array.from({ length: J }, () => [])
  comm.forEach((c, i) => members[c].push(i))
  const circles = members.map((m, j) => ({ j, r: Math.sqrt(m.length) * 1.0 + 0.8 })).filter((c) => members[c.j].length)
  packSiblings(circles.map((c) => Object.assign(c, { r: c.r * 1.06 })) as { r: number; x?: number; y?: number }[])
  const cs = circles as unknown as { j: number; r: number; x: number; y: number }[]
  const ext = Math.max(...cs.map((c) => Math.hypot(c.x, c.y) + c.r), 1)
  const x = new Array<number>(N).fill(0), y = new Array<number>(N).fill(0)
  for (const c of cs) {
    const m = members[c.j].slice().sort((a, b) => deg[b] - deg[a])
    const R = (c.r / 1.06 - 0.8) * 0.98 + 0.5
    m.forEach((i, t) => {
      const rr = m.length === 1 ? 0 : R * Math.sqrt((t + 0.5) / m.length), th = t * 2.399963
      x[i] = (c.x + rr * Math.cos(th)) / ext
      y[i] = (c.y + rr * Math.sin(th)) / ext
    })
  }
  return { x, y }
}

export const commColor = (c: number, dark: boolean) => `hsl(${(c * 137.508) % 360} ${dark ? 62 : 58}% ${dark ? 62 : 46}%)`

export default function GraphCanvas({ g, style, tip, caption, ratio = 0.78, edgeAlpha, onClickNode }: {
  g: GraphData; style: (i: number) => NodeStyle; tip?: (i: number) => string; caption?: string; ratio?: number; edgeAlpha?: number; onClickNode?: (i: number) => void
}) {
  const [wrap, w] = useWidth<HTMLDivElement>()
  const cv = useRef<HTMLCanvasElement>(null)
  const [hover, setHover] = useState<number | null>(null)
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)
  useEffect(() => {
    const mo = new MutationObserver(() => setTheme(document.documentElement.dataset.theme))
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => mo.disconnect()
  }, [])
  const pos = useMemo(() => podLayout(g.comm, g.deg), [g.comm, g.deg])
  const effRatio = w > 0 && w < 480 ? Math.max(ratio, 0.86) : ratio
  const H = w > 0 ? Math.max(230, Math.min(560, Math.round(w * effRatio))) : 260
  const pad = w > 0 && w < 480 ? 18 : 26
  const nodeScale = Math.min(1.5, Math.max(0.7, Math.sqrt(1200 / Math.max(g.ids.length, 1)) * (w / 800)))
  const ea = edgeAlpha ?? Math.min(0.28, 260 / Math.max(g.edges.length / 2, 1))
  const px = (v: number) => pad + ((v + 1) / 2) * (w - 2 * pad)
  const py = (v: number) => pad + ((1 - (v + 1) / 2)) * (H - 2 * pad)

  useEffect(() => {
    const c = cv.current
    if (!c || !w) return
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    c.width = w * dpr; c.height = H * dpr
    const ctx = c.getContext('2d')!
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, H)
    const dark = theme === 'dark'
    const css = getComputedStyle(document.documentElement)
    ctx.strokeStyle = css.getPropertyValue('--ink-3').trim() || '#888'
    ctx.globalAlpha = ea
    ctx.lineWidth = 0.6
    ctx.beginPath()
    for (let e = 0; e < g.edges.length; e += 2) {
      const a = g.edges[e], b = g.edges[e + 1]
      ctx.moveTo(px(pos.x[a]), py(pos.y[a])); ctx.lineTo(px(pos.x[b]), py(pos.y[b]))
    }
    ctx.stroke()
    ctx.globalAlpha = 1
    const ink = css.getPropertyValue('--ink').trim() || '#000'
    const rings: [number, number, NodeStyle][] = []
    for (let i = 0; i < g.ids.length; i++) {
      const s = style(i)
      const r = s.r ?? (1.5 + Math.min(g.deg[i], 40) * 0.06) * nodeScale
      ctx.globalAlpha = s.alpha ?? 1
      ctx.fillStyle = s.color ?? commColor(g.comm[i], dark)
      ctx.beginPath(); ctx.arc(px(pos.x[i]), py(pos.y[i]), r, 0, 6.2832); ctx.fill()
      if (s.ring) rings.push([i, r, s])
    }
    ctx.globalAlpha = 1
    for (const [i, r, s] of rings) {
      ctx.lineWidth = s.ring === 'seed' ? 2 : 2.4
      ctx.strokeStyle = s.ring === 'hl' ? '#e11d48' : ink
      ctx.setLineDash(s.ring === 'new' ? [] : [3, 2.5])
      ctx.beginPath(); ctx.arc(px(pos.x[i]), py(pos.y[i]), r + (s.ring === 'new' ? 6 : 4), 0, 6.2832); ctx.stroke()
    }
    ctx.setLineDash([])
    if (hover != null) {
      ctx.strokeStyle = ink; ctx.lineWidth = 1.5
      ctx.beginPath(); ctx.arc(px(pos.x[hover]), py(pos.y[hover]), 9, 0, 6.2832); ctx.stroke()
    }
  })

  const find = (mx: number, my: number) => {
    let best: number | null = null, bd = 16 * 16
    for (let i = 0; i < g.ids.length; i++) {
      const d = (px(pos.x[i]) - mx) ** 2 + (py(pos.y[i]) - my) ** 2
      if (d < bd) { bd = d; best = i }
    }
    return best
  }
  const tipPad = Math.min(100, Math.max(60, w * 0.28))
  return (
    <div className="canvas-wrap" ref={wrap} style={{ minHeight: H }}>
      <canvas ref={cv} style={{ width: w, height: H, cursor: onClickNode && hover != null ? 'pointer' : 'default' }}
        onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setHover(find(e.clientX - r.left, e.clientY - r.top)) }}
        onPointerLeave={() => setHover(null)}
        onClick={() => hover != null && onClickNode?.(hover)} role="img" aria-label={caption ?? 'Đồ thị mạng'} />
      {caption && <span className="tag-cap">{caption}</span>}
      {hover != null && tip && <div className="tip" style={{ left: Math.min(Math.max(px(pos.x[hover]), tipPad), Math.max(tipPad, w - tipPad)), top: Math.max(40, py(pos.y[hover])) }}>{tip(hover)}</div>}
    </div>
  )
}
