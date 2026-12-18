import { useEffect, useState, type ComponentType } from 'react'
import { Moon, Sun, LayoutDashboard, BookOpen, Database, FlaskConical, Network, Table2, LineChart, SlidersHorizontal, PanelLeftClose, PanelLeftOpen, Menu, X } from 'lucide-react'
import { useBackend, type Config } from './api'
import { applyConfig } from './stats'
import Overview from './pages/Overview'
import Theory from './pages/Theory'
import Data from './pages/Data'
import Experiment from './pages/Experiment'
import Visualize from './pages/Visualize'
import Results from './pages/Results'
import Analysis from './pages/Analysis'
import Params from './pages/Params'

export interface PageProps { backend: 'checking' | 'up' | 'down'; go: (id: string) => void; cfg: Config | null }

const PAGES: { id: string; label: string; icon: typeof LayoutDashboard; C: ComponentType<PageProps>; group: string }[] = [
  { id: 'tong-quan', label: 'Tổng quan', icon: LayoutDashboard, C: Overview, group: 'Giới thiệu' },
  { id: 'ly-thuyet', label: 'Lý thuyết', icon: BookOpen, C: Theory, group: 'Giới thiệu' },
  { id: 'du-lieu', label: 'Dữ liệu', icon: Database, C: Data, group: 'Giới thiệu' },
  { id: 'tham-so', label: 'Tham số', icon: SlidersHorizontal, C: Params, group: 'Giới thiệu' },
  { id: 'thuc-nghiem', label: 'Chạy thực nghiệm', icon: FlaskConical, C: Experiment, group: 'Thực nghiệm' },
  { id: 'visualize', label: 'Visualize', icon: Network, C: Visualize, group: 'Thực nghiệm' },
  { id: 'ket-qua', label: 'Bảng kết quả', icon: Table2, C: Results, group: 'Kết quả' },
  { id: 'phan-tich', label: 'Phân tích', icon: LineChart, C: Analysis, group: 'Kết quả' },
]

function useHash() {
  const read = () => location.hash.replace(/^#\/?/, '').split('?')[0] || 'tong-quan'
  const [h, setH] = useState(read)
  useEffect(() => {
    const f = () => { setH(read()); window.scrollTo(0, 0) }
    addEventListener('hashchange', f)
    return () => removeEventListener('hashchange', f)
  }, [])
  return h
}

function useTheme() {
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try { const s = localStorage.getItem('theme'); if (s === 'light' || s === 'dark') return s } catch { /* storage unavailable */ }
    return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('theme', theme) } catch { /* ignore */ }
  }, [theme])
  return [theme, () => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))] as const
}

const BrandLogo = () => (
  <span className="brand-mark" aria-hidden>
    <svg width="15" height="15" viewBox="0 0 32 32"><g stroke="#fff" strokeWidth="2.6" opacity=".75"><path d="M9 21l7-11 7 11M9 21h14" fill="none" /></g><g fill="#fff"><circle cx="16" cy="10" r="4" /><circle cx="9" cy="21" r="3.4" /><circle cx="23" cy="21" r="3.4" /></g></svg>
  </span>
)

export default function App() {
  const id = useHash()
  const [theme, toggle] = useTheme()
  const { cfg, state } = useBackend()
  if (cfg) applyConfig(cfg)
  const [collapsed, setCollapsed] = useState(false)
  const [mobOpen, setMobOpen] = useState(false)
  const page = PAGES.find((p) => p.id === id) ?? PAGES[0]
  const go = (to: string) => { setMobOpen(false); location.hash = `/${to}` }

  useEffect(() => {
    if (!mobOpen) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setMobOpen(false) }
    const onHash = () => setMobOpen(false)
    window.addEventListener('keydown', onKey)
    window.addEventListener('hashchange', onHash)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('hashchange', onHash)
    }
  }, [mobOpen])

  return (
    <div className="app" data-collapsed={collapsed} data-mob-open={mobOpen}>
      <header className="mob-header">
        <div className="mob-bar">
          <a className="brand" href="#/tong-quan" onClick={() => setMobOpen(false)}>
            <BrandLogo />
            <span className="t">DASIM<small>Diversity-Aware IM</small></span>
          </a>
          <div className="mob-actions">
            <div className="status" data-s={state} title="Backend Python (server/app.py)">
              <i /><span className="txt">{state === 'up' ? 'Sẵn sàng' : state === 'down' ? 'Tắt' : '…'}</span>
            </div>
            <button className="icon-btn" onClick={toggle} aria-label="Đổi giao diện sáng/tối" title="Đổi giao diện">{theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}</button>
            <button className="icon-btn mob-menu-btn" onClick={() => setMobOpen((o) => !o)} aria-expanded={mobOpen} aria-label="Mở menu điều hướng">
              {mobOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>
        <nav className="mob-tabs" aria-label="Điều hướng nhanh">
          {PAGES.map((p) => (
            <a key={p.id} className="mob-tab" href={`#/${p.id}`} aria-current={p.id === page.id ? 'page' : undefined} onClick={() => setMobOpen(false)}>
              <p.icon size={15} /><span>{p.label}</span>
            </a>
          ))}
        </nav>
      </header>

      {mobOpen && <div className="mob-backdrop" onClick={() => setMobOpen(false)} aria-hidden />}

      <aside className="side" aria-label="Thanh bên">
        <div className="side-top">
          <a className="brand" href="#/tong-quan" onClick={() => setMobOpen(false)}>
            <BrandLogo />
            <span className="t">DASIM<small>Diversity-Aware IM</small></span>
          </a>
          <button className="icon-btn mob-close-btn" onClick={() => setMobOpen(false)} aria-label="Đóng menu">
            <X size={17} />
          </button>
        </div>
        <nav className="side-nav" aria-label="Điều hướng chính">
          {PAGES.map((p, i) => {
            const head = i === 0 || p.group !== PAGES[i - 1].group ? <div className="navgrp" key={`g-${p.group}`}>{p.group}</div> : null
            return (
              <div key={p.id}>
                {head}
                <a className="navlink" href={`#/${p.id}`} aria-current={p.id === page.id ? 'page' : undefined} title={p.label} onClick={() => setMobOpen(false)}>
                  <p.icon size={18} /><span>{p.label}</span>
                </a>
              </div>
            )
          })}
        </nav>
        <div className="side-foot">
          <div className="status" data-s={state} title="Backend Python (server/app.py)">
            <i /><span className="txt">{state === 'up' ? 'Backend: sẵn sàng' : state === 'down' ? 'Backend: tắt' : 'Đang kiểm tra…'}</span>
          </div>
          <div className="row">
            <button className="icon-btn" onClick={toggle} aria-label="Đổi giao diện sáng/tối" title="Đổi giao diện">{theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}</button>
            <button className="icon-btn collapse-btn" onClick={() => setCollapsed((c) => !c)} aria-label="Thu gọn thanh bên" title="Thu gọn">{collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}</button>
          </div>
        </div>
      </aside>
      <main className="main" id="main">
        {state === 'down' && ['thuc-nghiem', 'visualize'].includes(page.id) && (
          <div className="banner" role="status">
            <span>Backend chưa chạy. Mở một terminal tại thư mục dự án và chạy:</span>
            <code>python -m uvicorn server.app:app --port {cfg?.values?.server?.port ?? 8765}</code>
          </div>
        )}
        <page.C key={`${page.id}:${cfg?.fingerprint ?? ''}`} backend={state} go={go} cfg={cfg} />
      </main>
    </div>
  )
}
