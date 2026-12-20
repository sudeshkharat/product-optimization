import { useState, useEffect, useRef } from 'react'

/* ── Speedometer logo (self-contained, same design as sidebar) ── */
function RevBoostLogoInline({ size = 56, uid = 'url' }) {
  const gB = `urlBlue_${uid}`, gF = `urlFace_${uid}`
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" fill="none">
      <defs>
        <linearGradient id={gB} x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#1d4ed8"/><stop offset="100%" stopColor="#60a5fa"/>
        </linearGradient>
        <radialGradient id={gF} cx="50%" cy="44%" r="58%">
          <stop offset="0%" stopColor="#1e293b"/><stop offset="100%" stopColor="#080f24"/>
        </radialGradient>
      </defs>
      <circle cx="50" cy="48" r="44" stroke="#1a2a3a" strokeWidth="3.5" fill="none"/>
      <circle cx="50" cy="48" r="41" stroke="#334155" strokeWidth="1" fill="none"/>
      <circle cx="50" cy="48" r="38.5" fill={`url(#${gF})`}/>
      <path d="M 17 67 A 38 38 0 1 1 83 67" stroke="#141f2e" strokeWidth="8" strokeLinecap="round" fill="none"/>
      <path d="M 17 67 A 38 38 0 1 1 83 67" stroke="#263447" strokeWidth="5.5" strokeLinecap="round" fill="none"/>
      <path d="M 17 67 A 38 38 0 0 1 69 15" stroke={`url(#${gB})`} strokeWidth="5.5" strokeLinecap="round" fill="none"/>
      <line x1="14" y1="68" x2="19" y2="65" stroke="#3d5068" strokeWidth="1.5"/>
      <line x1="8"  y1="48" x2="14" y2="48" stroke="#3d5068" strokeWidth="1.5"/>
      <line x1="14" y1="28" x2="19" y2="31" stroke="#3d5068" strokeWidth="1.5"/>
      <line x1="29" y1="12" x2="32" y2="17" stroke="#3d5068" strokeWidth="1.5"/>
      <line x1="50" y1="6"  x2="50" y2="12" stroke="#4f6580" strokeWidth="2"/>
      <line x1="71" y1="12" x2="68" y2="17" stroke="#2563EB" strokeWidth="2.5"/>
      <line x1="86" y1="28" x2="81" y2="31" stroke="#263447" strokeWidth="1.5"/>
      <line x1="92" y1="48" x2="86" y2="48" stroke="#263447" strokeWidth="1.5"/>
      <line x1="86" y1="68" x2="81" y2="65" stroke="#263447" strokeWidth="1.5"/>
      <line x1="47" y1="54" x2="66" y2="20" stroke={`url(#${gB})`} strokeWidth="2.8" strokeLinecap="round"/>
      <circle cx="50" cy="48" r="6.5" fill="#080f24" stroke="#2563EB" strokeWidth="2.2"/>
      <circle cx="50" cy="48" r="2.5" fill="#93c5fd"/>
    </svg>
  )
}

const HISTORY_KEY = 'fn_url_history'
const SCORES_KEY  = 'fn_score_history'
const MAX_HISTORY = 8

function scoreColor(v)  { return v >= 70 ? '#1d4ed8' : v >= 40 ? '#92400e' : '#991b1b' }
function scoreBg(v)     { return v >= 70 ? '#eff6ff' : v >= 40 ? '#fef3c7' : '#fee2e2' }
function scoreBorder(v) { return v >= 70 ? '#bfdbfe' : v >= 40 ? '#fcd34d' : '#fca5a5' }

const IC = {
  Link: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71"/>
      <path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71"/>
    </svg>
  ),
  ArrowRight: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>
    </svg>
  ),
  ChevronRight: () => (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="9 18 15 12 9 6"/>
    </svg>
  ),
  Check: () => (
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12"/>
    </svg>
  ),
  Trash: () => (
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
    </svg>
  ),
  Car: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" stroke="none">
      <path d="M18.92 6.01C18.72 5.42 18.16 5 17.5 5h-11c-.66 0-1.21.42-1.42 1.01L3 12v8c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-1h12v1c0 .55.45 1 1 1h1c.55 0 1-.45 1-1v-8l-2.08-5.99zM6.5 16c-.83 0-1.5-.67-1.5-1.5S5.67 13 6.5 13s1.5.67 1.5 1.5S7.33 16 6.5 16zm11 0c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zM5 11l1.5-4.5h11L19 11H5z"/>
    </svg>
  ),
  Clock: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>
    </svg>
  ),
}

const HOW_STEPS = [
  { n: 1, t: 'Paste URL',      d: 'Any eBay Motors /itm/ or /p/ link'     },
  { n: 2, t: 'AI Audit',       d: '100-point score in under 60 seconds'   },
  { n: 3, t: 'Optimize',       d: 'Specs, title, description — one click' },
  { n: 4, t: 'Export & Apply', d: 'CSV for eBay Seller Hub bulk edit'     },
]

const TRUST = ['eBay policy safe', 'No credit card', 'Export to CSV']

const ANIM = `
  @keyframes dropdownIn {
    from { opacity: 0; transform: translateY(-8px) scale(0.97); }
    to   { opacity: 1; transform: translateY(0) scale(1); }
  }
  @keyframes fadeUp {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0); }
  }
  @keyframes glitter {
    0%   { background-position: 200% center; }
    100% { background-position: -200% center; }
  }
`

function DropdownItem({ url, score, onSelect, isLast }) {
  const [hov, setHov] = useState(false)
  const id = url.match(/\/(itm|p)\/(\d+)/)?.[2]

  return (
    <button
      onMouseDown={e => { e.preventDefault(); onSelect(url) }}
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        width: '100%', display: 'flex', alignItems: 'center', gap: 11,
        padding: '10px 16px',
        background: hov ? '#F8FAFC' : '#fff',
        border: 'none', cursor: 'pointer', textAlign: 'left',
        borderBottom: isLast ? 'none' : '1px solid #f1f5f9',
        transition: 'background 0.1s',
      }}
    >
      <div style={{
        width: 34, height: 34, borderRadius: 9999, flexShrink: 0,
        background: hov ? '#f1f5f9' : '#f3f4f6',
        border: `1.5px solid ${hov ? '#cbd5e1' : '#e5e7eb'}`,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        color: hov ? '#374151' : '#6b7280',
        transition: 'all 0.1s',
      }}>
        <IC.Car/>
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <p style={{
          fontSize: 15, color: '#111827', fontWeight: 600,
          fontFamily: 'JetBrains Mono, monospace', letterSpacing: '-0.01em',
          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        }}>
          ebay.com/itm/{id ?? '…'}
        </p>
        <p style={{ fontSize: 13, color: '#6b7280', fontWeight: 500, marginTop: 1 }}>
          Click to re-analyze
        </p>
      </div>
      {score != null && (
        <span style={{
          fontSize: 12, fontWeight: 700, fontFamily: 'JetBrains Mono, monospace',
          color: scoreColor(score), flexShrink: 0,
          padding: '3px 10px', borderRadius: 9999,
          background: scoreBg(score), border: `1px solid ${scoreBorder(score)}`,
        }}>
          {score}/100
        </span>
      )}
      <div style={{ color: hov ? '#6b7280' : '#d1d5db', display: 'flex', flexShrink: 0, transition: 'color 0.1s' }}>
        <IC.ChevronRight/>
      </div>
    </button>
  )
}

export default function UrlInput({ onSubmit, authUser }) {
  const [url,         setUrl]         = useState('')
  const [err,         setErr]         = useState('')
  const [history,     setHistory]     = useState([])
  const [scores,      setScores]      = useState({})
  const [focused,     setFocused]     = useState(false)
  const [showHistory, setShowHistory] = useState(false)
  const inputRef    = useRef(null)
  const dropdownRef = useRef(null)

  useEffect(() => {
    try {
      setHistory(JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]'))
      setScores(JSON.parse(localStorage.getItem(SCORES_KEY)  || '{}'))
    } catch {}
    setTimeout(() => inputRef.current?.focus(), 120)
  }, [])

  useEffect(() => {
    function onDown(e) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setShowHistory(false)
      }
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [])

  function validate(v) {
    if (!v.trim()) return 'Please paste an eBay listing URL.'
    if (!/ebay\.com\/(itm|p)\/\d+/.test(v)) return 'Must be an eBay listing URL — ebay.com/itm/… or /p/…'
    return ''
  }

  function handleSubmit(e) {
    e.preventDefault()
    const e2 = validate(url)
    if (e2) { setErr(e2); return }
    const u = url.trim()
    const h = [u, ...history.filter(x => x !== u)].slice(0, MAX_HISTORY)
    setHistory(h)
    localStorage.setItem(HISTORY_KEY, JSON.stringify(h))
    setShowHistory(false)
    onSubmit(u)
  }

  function handleHistorySelect(u) {
    setUrl(u)
    setErr('')
    setShowHistory(false)
  }

  function clearHistory() {
    localStorage.removeItem(HISTORY_KEY)
    localStorage.removeItem(SCORES_KEY)
    setHistory([])
    setScores({})
    setShowHistory(false)
  }

  const used  = authUser?.uses_today  ?? 0
  const limit = authUser?.daily_limit ?? 3
  const left  = authUser?.is_admin ? '∞' : Math.max(limit - used, 0)
  const isLow = !authUser?.is_admin && left <= 1

  return (
    <div className="animate-fadeIn" style={{ paddingTop: 8, position: 'relative', zIndex: 1 }}>
      <style>{ANIM}</style>

      {/* ── Status row ── */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        marginBottom: 36,
        animation: 'fadeUp 0.3s ease-out both',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span className="pulse-dot" style={{ width: 7, height: 7, borderRadius: '50%', background: '#2563EB', display: 'inline-block' }}/>
          <span style={{ fontSize: 15, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#6b7280' }}>
            New Analysis
          </span>
        </div>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 5,
          padding: '5px 14px', borderRadius: 9999,
          background: isLow ? '#fee2e2' : '#f3f4f6',
          border: `1px solid ${isLow ? '#fca5a5' : '#e5e7eb'}`,
        }}>
          <span style={{ fontSize: 16, fontWeight: 700, fontFamily: 'JetBrains Mono, monospace', color: isLow ? '#dc2626' : '#2563EB' }}>
            {left}
          </span>
          <span style={{ fontSize: 15, fontWeight: 600, color: isLow ? '#b91c1c' : '#6b7280' }}>
            {authUser?.is_admin ? 'unlimited' : `/ ${limit} remaining`}
          </span>
        </div>
      </div>

      {/* ── Hero: Logo + Heading + Subtitle — all centered ── */}
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        textAlign: 'center', marginBottom: 42,
        animation: 'fadeUp 0.3s ease-out both',
      }}>
        {/* Logo */}
        <div style={{ marginBottom: 32 }}>
          <RevBoostLogoInline size={200}/>
        </div>

        {/* Heading */}
        <h1 style={{
          fontSize: 68, fontWeight: 800,
          letterSpacing: '-0.05em', lineHeight: 1.06, marginBottom: 18,
          animation: 'fadeUp 0.36s 0.04s ease-out both',
        }}>
          <span style={{ color: '#111827' }}>Analyze & Enhance Your </span>
          <span style={{ color: '#2563EB', fontWeight: 700 }}>eBay Motors</span>
          <span style={{ color: '#111827' }}> Listing</span>
        </h1>

        {/* Subtitle */}
        <p style={{
          fontSize: 22, fontWeight: 500, color: '#4b5563',
          lineHeight: 1.7, marginBottom: 0, maxWidth: 640,
          animation: 'fadeUp 0.36s 0.08s ease-out both',
        }}>
          AI-powered score, ranked optimization opportunities, and competitor intel — results in minutes.
        </p>
      </div>

      {/* ── Input row ── */}
      <form onSubmit={handleSubmit} style={{ animation: 'fadeUp 0.36s 0.12s ease-out both', position: 'relative', zIndex: 10 }}>
        <div ref={dropdownRef} style={{ position: 'relative', marginBottom: err ? 0 : 24 }}>
          <div style={{ display: 'flex', gap: 8, alignItems: 'stretch' }}>

            {/* URL input — capsule */}
            <div style={{
              flex: 1, display: 'flex', alignItems: 'center',
              borderRadius: 9999,
              background: '#fff',
              border: `1.5px solid ${focused ? '#2563eb' : '#d1d5db'}`,
              boxShadow: focused
                ? '0 0 0 4px rgba(37,99,235,0.12)'
                : '0 1px 4px rgba(0,0,0,0.07), 0 2px 10px rgba(0,0,0,0.04)',
              transition: 'all 0.18s',
            }}>
              <div style={{
                paddingLeft: 18, color: focused ? '#2563eb' : '#9ca3af',
                display: 'flex', flexShrink: 0, transition: 'color 0.18s',
              }}>
                <IC.Link/>
              </div>
              <input
                ref={inputRef}
                type="text"
                value={url}
                onChange={e => { setUrl(e.target.value); setErr('') }}
                onFocus={() => setFocused(true)}
                onBlur={() => setFocused(false)}
                placeholder="https://www.ebay.com/itm/175678901234"
                style={{
                  flex: 1, padding: '15px 14px',
                  background: 'transparent', color: '#111827',
                  fontSize: 19, fontWeight: 500, outline: 'none',
                  fontFamily: 'JetBrains Mono, monospace',
                  letterSpacing: '-0.01em',
                }}
              />
              {url && (
                <button
                  type="button"
                  onMouseDown={e => { e.preventDefault(); setUrl(''); setErr(''); inputRef.current?.focus() }}
                  style={{ paddingRight: 18, color: '#9ca3af', background: 'none', border: 'none', cursor: 'pointer', fontSize: 24, lineHeight: 1, display: 'flex' }}
                >×</button>
              )}
            </div>

            {/* History — capsule icon button */}
            {history.length > 0 && (
              <button
                type="button"
                onClick={() => setShowHistory(s => !s)}
                title="Recent listings"
                style={{
                  height: 54, width: 54, borderRadius: 9999, flexShrink: 0,
                  background: showHistory ? '#EFF6FF' : '#fff',
                  border: `1.5px solid ${showHistory ? '#2563EB' : '#d1d5db'}`,
                  boxShadow: showHistory
                    ? '0 0 0 4px rgba(37,99,235,0.12)'
                    : '0 1px 4px rgba(0,0,0,0.07)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  cursor: 'pointer',
                  color: showHistory ? '#2563EB' : '#6b7280',
                  transition: 'all 0.15s',
                }}
                onMouseEnter={e => { if (!showHistory) { e.currentTarget.style.borderColor = '#bfdbfe'; e.currentTarget.style.color = '#2563EB' } }}
                onMouseLeave={e => { if (!showHistory) { e.currentTarget.style.borderColor = '#d1d5db'; e.currentTarget.style.color = '#6b7280' } }}
              >
                <IC.Clock/>
              </button>
            )}

            {/* Analyze button — dark navy matching sidebar */}
            <button
              type="submit"
              className="btn-primary"
              style={{
                height: 54, padding: '0 28px',
                fontWeight: 700, fontSize: 19, flexShrink: 0, gap: 8,
                letterSpacing: '-0.01em',
                background: 'linear-gradient(135deg, #2563EB, #3B82F6)',
                boxShadow: '0 2px 8px rgba(37,99,235,0.3), 0 4px 20px rgba(37,99,235,0.15)',
                transition: 'all 0.15s',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.background = 'linear-gradient(135deg, #1d4ed8, #2563EB)'
                e.currentTarget.style.transform = 'translateY(-1px)'
                e.currentTarget.style.boxShadow = '0 4px 14px rgba(37,99,235,0.45), 0 6px 26px rgba(37,99,235,0.22)'
              }}
              onMouseLeave={e => {
                e.currentTarget.style.background = 'linear-gradient(135deg, #2563EB, #3B82F6)'
                e.currentTarget.style.transform = 'none'
                e.currentTarget.style.boxShadow = '0 2px 8px rgba(37,99,235,0.3), 0 4px 20px rgba(37,99,235,0.15)'
              }}
            >
              Analyze listing <IC.ArrowRight/>
            </button>
          </div>

          {/* ── Dropdown ── */}
          {showHistory && history.length > 0 && (
            <div style={{
              position: 'absolute', top: 'calc(100% + 10px)', right: 0,
              width: 420, zIndex: 9999,
              background: '#fff',
              border: '1.5px solid #E5E7EB',
              borderRadius: 16,
              boxShadow: '0 4px 10px rgba(0,0,0,0.07), 0 20px 60px rgba(0,0,0,0.06)',
              overflow: 'hidden',
              animation: 'dropdownIn 0.18s cubic-bezier(0.16,1,0.3,1) both',
              transformOrigin: 'top right',
            }}>
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                padding: '11px 16px',
                background: '#fafafa',
                borderBottom: '1px solid #e5e7eb',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                  <span style={{ color: '#6b7280', display: 'flex' }}><IC.Clock/></span>
                  <span style={{ fontSize: 15, fontWeight: 700, color: '#374151', letterSpacing: '0.06em', textTransform: 'uppercase' }}>
                    Recent Listings
                  </span>
                </div>
                <button
                  onMouseDown={e => { e.preventDefault(); clearHistory() }}
                  style={{
                    fontSize: 15, fontWeight: 600, color: '#9ca3af',
                    background: 'none', border: 'none', cursor: 'pointer',
                    display: 'flex', alignItems: 'center', gap: 4,
                    padding: '3px 7px', borderRadius: 9999,
                    transition: 'color 0.1s',
                  }}
                  onMouseEnter={e => e.currentTarget.style.color = '#dc2626'}
                  onMouseLeave={e => e.currentTarget.style.color = '#9ca3af'}
                >
                  <IC.Trash/> Clear all
                </button>
              </div>
              {history.slice(0, 5).map((u, i) => (
                <DropdownItem
                  key={u}
                  url={u}
                  score={scores[u] ?? null}
                  onSelect={handleHistorySelect}
                  isLast={i === Math.min(history.length, 5) - 1}
                />
              ))}
            </div>
          )}
        </div>

        {err && (
          <div style={{
            display: 'flex', alignItems: 'center', gap: 7,
            padding: '10px 16px', borderRadius: 9999,
            background: '#fee2e2', border: '1px solid #fca5a5',
            marginBottom: 20,
          }}>
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#dc2626" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
            <span style={{ fontSize: 17, fontWeight: 600, color: '#dc2626' }}>{err}</span>
          </div>
        )}
      </form>

      {/* ── Trust pills ── */}
      <div style={{
        display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 48,
        justifyContent: 'center',
        animation: 'fadeUp 0.36s 0.16s ease-out both',
        position: 'relative', zIndex: 0,
      }}>
        {TRUST.map((t, i) => (
          <div key={t} style={{
            display: 'flex', alignItems: 'center', gap: 7,
            padding: '7px 16px', borderRadius: 9999,
            background: '#fff',
            border: '1.5px solid #e5e7eb',
            boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
            animation: `fadeUp 0.32s ${0.18 + i * 0.05}s ease-out both`,
          }}>
            <span style={{ color: '#2563EB', display: 'flex', flexShrink: 0 }}><IC.Check/></span>
            <span style={{ fontSize: 17, fontWeight: 700, color: '#1f2937' }}>{t}</span>
          </div>
        ))}
      </div>

      {/* ── Steps — plain horizontal text ── */}
      <div style={{
        display: 'flex', alignItems: 'flex-start',
        paddingTop: 22, borderTop: '1px solid #e5e7eb',
        animation: 'fadeUp 0.36s 0.2s ease-out both',
        position: 'relative', zIndex: 0,
      }}>
        {HOW_STEPS.map((s, i) => (
          <div key={s.n} style={{ display: 'flex', alignItems: 'flex-start', flex: 1 }}>
            <div style={{ flex: 1 }}>
              <p style={{ fontSize: 17, fontWeight: 800, color: '#111827', lineHeight: 1.3, display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ fontSize: 13, fontWeight: 700, color: '#9ca3af', fontFamily: 'JetBrains Mono, monospace' }}>0{s.n}</span>
                {s.t}
              </p>
              <p style={{ fontSize: 15, fontWeight: 500, color: '#6b7280', marginTop: 3, lineHeight: 1.5 }}>{s.d}</p>
            </div>
            {i < HOW_STEPS.length - 1 && (
              <div style={{ width: 1, height: 34, background: '#e5e7eb', flexShrink: 0, margin: '0 16px' }}/>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
