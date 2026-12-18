import { useRef, useState, type ReactNode } from 'react'
import { Download } from 'lucide-react'
import { scaleLinear, scaleBand, extent } from 'd3'
import { useWidth, fmt } from '../lib'
import { downloadSvg } from '../api'

export function ChartFrame({ title, sub, svgRef, children, actions }: { title: string; sub?: string; svgRef?: React.RefObject<SVGSVGElement | null>; children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="card">
      <div className="card-h">
        <div>
          <div className="chart-title">{title}</div>
          {sub && <div className="chart-sub">{sub}</div>}
        </div>
        {actions}
        {svgRef && (
          <button className="btn sm" style={{ flexShrink: 0 }} title="Tải hình SVG" onClick={() => downloadSvg(svgRef.current, `${title.replace(/\W+/g, '_')}.svg`)}>
            <Download size={13} /> SVG
          </button>
        )}
      </div>
      {children}
    </div>
  )
}

export interface Pt { x: number; y: number; lo?: number; hi?: number; tip?: string }
export interface Series { name: string; color: string; dash?: string; pts: Pt[]; bold?: boolean; marker?: boolean; line?: boolean }

export function LineChart({ series, xLabel, yLabel, height = 340, xFmt, yFmt, xDomain, yDomain, title, sub, hiddenInit = [], legend = true }: {
  series: Series[]; xLabel: string; yLabel: string; height?: number; xFmt?: (x: number) => string; yFmt?: (y: number) => string
  xDomain?: [number, number]; yDomain?: [number, number]; title: string; sub?: string; hiddenInit?: string[]; legend?: boolean
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const svg = useRef<SVGSVGElement>(null)
  const [hidden, setHidden] = useState<Set<string>>(new Set(hiddenInit))
  const [hover, setHover] = useState<{ s: Series; p: Pt } | null>(null)
  const vis = series.filter((s) => !hidden.has(s.name) && s.pts.length)
  const compact = w > 0 && w < 480
  const H = compact ? Math.min(height, 260) : w < 640 ? Math.min(height, 300) : height
  const m = compact ? { t: 12, r: 12, b: 42, l: 46 } : { t: 14, r: 18, b: 46, l: 56 }
  const all = vis.flatMap((s) => s.pts)
  const xe = xDomain ?? (extent(all, (p) => p.x) as [number, number])
  const ys = all.flatMap((p) => [p.y, p.lo ?? p.y, p.hi ?? p.y])
  const ye = yDomain ?? ([Math.min(...ys), Math.max(...ys)] as [number, number])
  const sx = scaleLinear().domain(xe[0] === xe[1] ? [xe[0] - 1, xe[1] + 1] : xe).range([m.l, Math.max(w - m.r, m.l + 20)]).nice()
  const sy = scaleLinear().domain(ye[0] === ye[1] ? [ye[0] - 1, ye[1] + 1] : ye).range([H - m.b, m.t]).nice()
  const xf = xFmt ?? ((x) => String(x))
  const yf = yFmt ?? ((y) => fmt(y, y % 1 ? 1 : 0))
  const near = (mx: number, my: number) => {
    let best: { s: Series; p: Pt } | null = null, bd = 30 * 30
    for (const s of vis) for (const p of s.pts) {
      const d = (sx(p.x) - mx) ** 2 + (sy(p.y) - my) ** 2
      if (d < bd) { bd = d; best = { s, p } }
    }
    return best
  }
  const xTicks = sx.ticks(Math.max(3, Math.floor(w / (compact ? 85 : 90))))
  const yTicks = sy.ticks(compact ? 4 : 5)
  const tipPad = Math.min(110, Math.max(60, w * 0.28))
  return (
    <ChartFrame title={title} sub={sub} svgRef={svg}>
      <div className="chart-box" ref={ref} style={{ minHeight: H }}>
        {w > 0 && (
          <svg ref={svg} width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={title}
            onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setHover(near(e.clientX - r.left, e.clientY - r.top)) }}
            onPointerLeave={() => setHover(null)}>
            <rect x="0" y="0" width={w} height={H} fill="var(--surface)" />
            <g className="grid">
              {yTicks.map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={sy(t)} y2={sy(t)} />)}
              {xTicks.map((t) => <line key={t} y1={m.t} y2={H - m.b} x1={sx(t)} x2={sx(t)} />)}
            </g>
            <line className="domain" x1={m.l} x2={w - m.r} y1={H - m.b} y2={H - m.b} stroke="var(--rule-strong)" />
            {xTicks.map((t) => <text key={t} x={sx(t)} y={H - m.b + 16} textAnchor="middle" style={compact ? { fontSize: 11 } : undefined}>{xf(t)}</text>)}
            {yTicks.map((t) => <text key={t} x={m.l - 7} y={sy(t) + 4} textAnchor="end" style={compact ? { fontSize: 11 } : undefined}>{yf(t)}</text>)}
            <text className="axis-label" x={(m.l + w - m.r) / 2} y={H - 5} textAnchor="middle" style={compact ? { fontSize: 11.5 } : undefined}>{xLabel}</text>
            <text className="axis-label" transform={`translate(${compact ? 11 : 13} ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" style={compact ? { fontSize: 11.5 } : undefined}>{yLabel}</text>
            {vis.map((s) => {
              const pts = [...s.pts].sort((a, b) => a.x - b.x)
              const d = pts.map((p, i) => `${i ? 'L' : 'M'}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join('')
              const band = pts.every((p) => p.lo != null && p.hi != null)
              return (
                <g key={s.name}>
                  {band && pts.length > 1 && (
                    <path d={`${pts.map((p, i) => `${i ? 'L' : 'M'}${sx(p.x)},${sy(p.hi!)}`).join('')}${[...pts].reverse().map((p) => `L${sx(p.x)},${sy(p.lo!)}`).join('')}Z`} fill={s.color} opacity={0.14} />
                  )}
                  {s.line !== false && pts.length > 1 && <path d={d} fill="none" stroke={s.color} strokeWidth={s.bold ? 3 : 2} strokeDasharray={s.dash} strokeLinejoin="round" strokeLinecap="round" />}
                  {(s.marker ?? true) && pts.map((p, i) => <circle key={i} cx={sx(p.x)} cy={sy(p.y)} r={s.bold ? (compact ? 3.8 : 4.3) : (compact ? 2.8 : 3.2)} fill="var(--surface)" stroke={s.color} strokeWidth={2} />)}
                </g>
              )
            })}
            {hover && <circle cx={sx(hover.p.x)} cy={sy(hover.p.y)} r={9} fill="none" stroke="var(--ink)" strokeWidth={1.5} />}
          </svg>
        )}
        {hover && (
          <div className="tip" style={{ left: Math.min(Math.max(sx(hover.p.x), tipPad), Math.max(tipPad, w - tipPad)), top: Math.max(44, sy(hover.p.y)) }}>
            <b>{hover.s.name}</b><br />{hover.p.tip ?? `${xf(hover.p.x)} → ${yf(hover.p.y)}`}
          </div>
        )}
      </div>
      {legend && (
        <div className="legend" role="group" aria-label="Bật/tắt chuỗi">
          {series.map((s) => (
            <button key={s.name} aria-pressed={!hidden.has(s.name)} onClick={() => setHidden((h) => { const n = new Set(h); if (n.has(s.name)) n.delete(s.name); else n.add(s.name); return n })}>
              <svg width="22" height="10"><line x1="0" x2="22" y1="5" y2="5" stroke={s.color} strokeWidth={s.bold ? 3 : 2} strokeDasharray={s.dash} /></svg>{s.name}
            </button>
          ))}
        </div>
      )}
    </ChartFrame>
  )
}

export interface Bar { label: string; value: number; ci?: number; color?: string; note?: string }
export function BarChart({ bars, title, sub, xLabel, height, xFmt, domain, refLines = [], footer }: {
  bars: Bar[]; title: string; sub?: string; xLabel: string; height?: number; xFmt?: (v: number) => string; domain?: [number, number]; refLines?: { v: number; label: string }[]; footer?: ReactNode
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const svg = useRef<SVGSVGElement>(null)
  const compact = w > 0 && w < 480
  const rowH = compact ? 27 : 30
  const H = height ?? bars.length * rowH + 52
  const maxLen = Math.max(...bars.map((b) => b.label.length), 6)
  const charW = compact ? 5.8 : 6.4
  const lw = Math.min(220, Math.max(compact ? 88 : 110, Math.min(maxLen * charW + 16, w * (compact ? 0.44 : 0.38))))
  const maxChars = Math.max(10, Math.floor((lw - 12) / charW))
  const hasNote = bars.some((b) => b.note)
  const rPad = hasNote ? (compact ? 94 : 118) : (compact ? 46 : 56)
  const m = { t: 8, r: rPad, b: 38, l: lw }
  const mx = domain ?? [0, Math.max(...bars.map((b) => b.value + (b.ci ?? 0)), 1e-9) * 1.05]
  const sx = scaleLinear().domain(mx).range([m.l, Math.max(w - m.r, m.l + 20)])
  const sy = scaleBand<number>().domain(bars.map((_, i) => i)).range([m.t, H - m.b]).padding(0.28)
  const xf = xFmt ?? ((v: number) => fmt(v, v < 1 ? 2 : 1))
  const ticks = sx.ticks(compact ? 3 : 5)
  return (
    <ChartFrame title={title} sub={sub} svgRef={svg}>
      <div className="chart-box" ref={ref} style={{ minHeight: H }}>
        {w > 0 && (
          <svg ref={svg} width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={title}>
            <rect width={w} height={H} fill="var(--surface)" />
            <g className="grid">{ticks.map((t) => <line key={t} x1={sx(t)} x2={sx(t)} y1={m.t} y2={H - m.b} />)}</g>
            {ticks.map((t) => <text key={t} x={sx(t)} y={H - m.b + 16} textAnchor="middle" style={compact ? { fontSize: 11 } : undefined}>{xf(t)}</text>)}
            <text className="axis-label" x={(m.l + w - m.r) / 2} y={H - 4} textAnchor="middle" style={compact ? { fontSize: 11.5 } : undefined}>{xLabel}</text>
            {refLines.map((r) => (
              <g key={r.label}><line x1={sx(r.v)} x2={sx(r.v)} y1={m.t} y2={H - m.b} stroke="var(--ink-3)" strokeDasharray="4 3" />
                <text x={sx(r.v)} y={m.t - 1} textAnchor="middle" style={{ fontSize: 10.5 }}>{r.label}</text></g>
            ))}
            {bars.map((b, i) => (
              <g key={i}>
                <title>{b.label}: {xf(b.value)}{b.note ? ` ${b.note}` : ''}</title>
                <text x={m.l - 8} y={(sy(i) ?? 0) + sy.bandwidth() / 2 + 4} textAnchor="end" style={{ fill: 'var(--ink-2)', fontSize: compact ? 11 : 12 }}>
                  {b.label.length > maxChars ? b.label.slice(0, Math.max(1, maxChars - 1)) + '…' : b.label}
                </text>
                <rect x={m.l} y={sy(i)} width={Math.max(0, sx(b.value) - m.l)} height={sy.bandwidth()} rx={4} fill={b.color ?? 'var(--accent)'} opacity={0.9} />
                {b.ci ? <line x1={sx(b.value - b.ci)} x2={sx(b.value + b.ci)} y1={(sy(i) ?? 0) + sy.bandwidth() / 2} y2={(sy(i) ?? 0) + sy.bandwidth() / 2} stroke="var(--ink)" strokeWidth={1.4} /> : null}
                <text x={sx(b.value + (b.ci ?? 0)) + 5} y={(sy(i) ?? 0) + sy.bandwidth() / 2 + 4} style={{ fill: 'var(--ink)', fontWeight: 600, fontSize: compact ? 10.5 : 11.5 }}>{xf(b.value)}{b.note ? ` ${b.note}` : ''}</text>
              </g>
            ))}
          </svg>
        )}
      </div>
      {footer}
    </ChartFrame>
  )
}

export function Scatter({ groups, xLabel, yLabel, title, sub, height = 340, xFmt, yFmt }: {
  groups: { name: string; color: string; hollow?: boolean; pts: (Pt & { r?: number })[] }[]; xLabel: string; yLabel: string; title: string; sub?: string; height?: number; xFmt?: (x: number) => string; yFmt?: (y: number) => string
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const svg = useRef<SVGSVGElement>(null)
  const [hover, setHover] = useState<{ p: Pt; g: string } | null>(null)
  const compact = w > 0 && w < 480
  const H = compact ? 260 : w < 640 ? 300 : height
  const m = compact ? { t: 12, r: 12, b: 42, l: 46 } : { t: 12, r: 18, b: 46, l: 54 }
  const all = groups.flatMap((g) => g.pts)
  const xe = extent(all, (p) => p.x) as [number, number], ye = extent(all, (p) => p.y) as [number, number]
  const sx = scaleLinear().domain([Math.min(0, xe[0]), xe[1]]).nice().range([m.l, Math.max(w - m.r, m.l + 20)])
  const sy = scaleLinear().domain([Math.min(0, ye[0]), ye[1]]).nice().range([H - m.b, m.t])
  const xf = xFmt ?? ((v) => fmt(v, 2)), yf = yFmt ?? ((v) => fmt(v, v % 1 ? 1 : 0))
  const xTicks = sx.ticks(compact ? 4 : 6)
  const yTicks = sy.ticks(compact ? 4 : 5)
  const tipPad = Math.min(110, Math.max(60, w * 0.28))
  return (
    <ChartFrame title={title} sub={sub} svgRef={svg}>
      <div className="chart-box" ref={ref} style={{ minHeight: H }}>
        {w > 0 && (
          <svg ref={svg} width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={title}>
            <rect width={w} height={H} fill="var(--surface)" />
            <g className="grid">{yTicks.map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={sy(t)} y2={sy(t)} />)}</g>
            <line className="domain" x1={m.l} x2={w - m.r} y1={H - m.b} y2={H - m.b} stroke="var(--rule-strong)" />
            {xTicks.map((t) => <text key={t} x={sx(t)} y={H - m.b + 16} textAnchor="middle" style={compact ? { fontSize: 11 } : undefined}>{xf(t)}</text>)}
            {yTicks.map((t) => <text key={t} x={m.l - 7} y={sy(t) + 4} textAnchor="end" style={compact ? { fontSize: 11 } : undefined}>{yf(t)}</text>)}
            <text className="axis-label" x={(m.l + w - m.r) / 2} y={H - 5} textAnchor="middle" style={compact ? { fontSize: 11.5 } : undefined}>{xLabel}</text>
            <text className="axis-label" transform={`translate(${compact ? 11 : 13} ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" style={compact ? { fontSize: 11.5 } : undefined}>{yLabel}</text>
            {groups.map((g) => g.pts.map((p, i) => (
              <circle key={g.name + i} cx={sx(p.x)} cy={sy(p.y)} r={p.r ?? (compact ? 4.8 : 5.5)} fill={g.color} fillOpacity={g.hollow ? 0.18 : 0.85} stroke={g.color} strokeWidth={1.7}
                onPointerEnter={() => setHover({ p, g: g.name })} onPointerLeave={() => setHover(null)} />
            )))}
          </svg>
        )}
        {hover && <div className="tip" style={{ left: Math.min(Math.max(sx(hover.p.x), tipPad), Math.max(tipPad, w - tipPad)), top: Math.max(44, sy(hover.p.y)) }}><b>{hover.g}</b><br />{hover.p.tip ?? `${xf(hover.p.x)} · ${yf(hover.p.y)}`}</div>}
      </div>
      <div className="legend">{groups.map((g) => <span key={g.name} style={{ display: 'inline-flex', alignItems: 'center', gap: 7 }}><i className="dot" style={{ background: g.color }} />{g.name}</span>)}</div>
    </ChartFrame>
  )
}
