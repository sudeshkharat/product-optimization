import { useState, useEffect } from 'react'

const API     = import.meta.env.VITE_API_URL || ''
const API_KEY = import.meta.env.VITE_API_KEY || ''

function scoreColor(v)    { return v >= 70 ? '#26a541' : v >= 40 ? '#ff9f00' : '#EF4444' }
function scoreColorSoft(v){ return v >= 70 ? '#D1FAE5' : v >= 40 ? '#FEF3C7' : '#FEE2E2' }
function fmt(n) { return `$${Number(n).toFixed(2)}` }

/* ══════════════════════════════════════════════════════════════════
   PRICE INTELLIGENCE
══════════════════════════════════════════════════════════════════ */
function PriceIntelligence({ intel }) {
  const [animated, setAnimated] = useState(false)
  useEffect(() => { const t = setTimeout(() => setAnimated(true), 300); return () => clearTimeout(t) }, [])
  if (!intel?.count) return null

  const { min, max, median, avg } = intel
  const range = max - min || 1
  const pct   = v => ((v - min) / range) * 100

  return (
    <div className="d-card" style={{ borderRadius: 16, padding: '24px' }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <p className="section-label" style={{ marginBottom: 4 }}>Price Intelligence</p>
          <p style={{ fontSize: 24, fontWeight: 800, color: '#0F172A', letterSpacing: '-0.03em', fontFamily: 'JetBrains Mono, monospace' }}>
            {fmt(avg)}
          </p>
          <p style={{ fontSize: 12, color: '#94A3B8', marginTop: 3 }}>{intel.count} active listings · market average</p>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          {[
            { label: 'Low',    val: fmt(min),    color: '#26a541' },
            { label: 'Median', val: fmt(median), color: '#ff9f00' },
            { label: 'High',   val: fmt(max),    color: '#EF4444' },
            { label: 'Avg',    val: fmt(avg),    color: '#64748B' },
          ].map(({ label, val, color }) => (
            <div key={label} style={{ textAlign: 'right' }}>
              <p style={{ fontSize: 9, color: '#94A3B8', textTransform: 'uppercase', letterSpacing: '0.06em', fontWeight: 600, marginBottom: 2 }}>{label}</p>
              <p style={{ fontSize: 13, fontWeight: 700, color, fontFamily: 'JetBrains Mono, monospace' }}>{val}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Range bar */}
      <div style={{ position: 'relative', height: 8, background: '#F1F5F9', borderRadius: 8, marginBottom: 12 }}>
        <div style={{
          position: 'absolute', left: 0, top: 0, height: '100%',
          width: animated ? '100%' : '0%',
          background: 'linear-gradient(90deg, #D1FAE5, #FEF3C7, #FEE2E2)',
          borderRadius: 8, transition: 'width 0.8s cubic-bezier(0.4,0,0.2,1)',
        }}/>
        {[{ val: median, color: '#ff9f00', label: `Median ${fmt(median)}` }, { val: avg, color: '#64748B', label: `Avg ${fmt(avg)}` }].map(m => (
          <div key={m.label} style={{ position: 'absolute', left: `${pct(m.val)}%`, top: '50%', transform: 'translate(-50%,-50%)', zIndex: 2 }}>
            <div style={{ width: 10, height: 10, borderRadius: '50%', background: m.color, border: '2px solid white', boxShadow: '0 1px 4px rgba(0,0,0,0.15)' }}/>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        {[{ val: median, color: '#ff9f00', label: 'Median' }, { val: avg, color: '#64748B', label: 'Average' }].map(m => (
          <div key={m.label} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
            <div style={{ width: 6, height: 6, borderRadius: '50%', background: m.color }}/>
            <span style={{ fontSize: 11, color: '#64748B' }}>{m.label} — {fmt(m.val)}</span>
          </div>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: '#94A3B8' }}>Range: {fmt(min)} – {fmt(max)}</span>
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   KEYWORD GAP ANALYSIS
══════════════════════════════════════════════════════════════════ */
function KeywordGaps({ gaps, yourTitle = '' }) {
  const [animated, setAnimated] = useState(false)
  useEffect(() => { const t = setTimeout(() => setAnimated(true), 400); return () => clearTimeout(t) }, [])
  if (!gaps?.length) return null

  const maxCount = Math.max(...gaps.map(g => g.count), 1)
  const inYours  = kw => yourTitle.toLowerCase().includes(kw.toLowerCase())
  const missing  = gaps.filter(g => !inYours(g.keyword)).length

  return (
    <div className="d-card" style={{ borderRadius: 16, padding: '24px' }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <p className="section-label" style={{ marginBottom: 4 }}>SEO Keyword Gaps</p>
          <p style={{ fontSize: 13, color: '#64748B' }}>Keywords in 2+ competitor titles</p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: '#D1FAE5', color: '#059669', border: '1px solid #A7F3D0' }}>
            {gaps.length - missing} in yours
          </span>
          {missing > 0 && (
            <span style={{ padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 600, background: '#FEE2E2', color: '#DC2626', border: '1px solid #FECACA' }}>
              {missing} missing
            </span>
          )}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {gaps.map(({ keyword, count }) => {
          const has   = inYours(keyword)
          const pct   = (count / maxCount) * 100
          const color = has ? '#26a541' : '#EF4444'
          return (
            <div key={keyword}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 5 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: 10, padding: '2px 7px', borderRadius: 4, fontWeight: 600, background: has ? '#D1FAE5' : '#FEE2E2', color: has ? '#059669' : '#DC2626', border: `1px solid ${has ? '#A7F3D0' : '#FECACA'}` }}>
                    {has ? '✓' : '✗'}
                  </span>
                  <span style={{ fontSize: 13, fontWeight: 500, color: '#0F172A' }}>{keyword}</span>
                </div>
                <span style={{ fontSize: 11, color: '#94A3B8', fontFamily: 'JetBrains Mono, monospace' }}>{count}×</span>
              </div>
              <div style={{ height: 4, background: '#F1F5F9', borderRadius: 4, overflow: 'hidden' }}>
                <div style={{ width: animated ? `${pct}%` : '0%', height: '100%', background: color, borderRadius: 4, transition: 'width 0.7s cubic-bezier(0.4,0,0.2,1)', opacity: has ? 0.7 : 1 }}/>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   COMPETITOR ROW
══════════════════════════════════════════════════════════════════ */
function CompetitorRow({ item, rank, isYours }) {
  const [open, setOpen] = useState(false)
  const color = scoreColor(item.title_score)
  const soft  = scoreColorSoft(item.title_score)

  return (
    <div style={{
      borderRadius: 12,
      border: `1px solid ${isYours ? '#BFDBFE' : open ? 'rgba(15,23,42,0.12)' : 'rgba(15,23,42,0.07)'}`,
      background: isYours ? '#EFF6FF' : open ? '#FAFBFD' : '#FFFFFF',
      overflow: 'hidden', transition: 'all 0.15s',
    }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{ width: '100%', padding: '12px 16px', textAlign: 'left', background: 'none', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'flex-start', gap: 12 }}>

        {/* Rank */}
        <div style={{
          width: 24, height: 24, borderRadius: '50%', flexShrink: 0, marginTop: 1,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 10, fontWeight: 700, fontFamily: 'JetBrains Mono, monospace',
          background: isYours ? '#BFDBFE' : '#F1F5F9',
          color: isYours ? '#1D4ED8' : '#64748B',
        }}>
          {isYours ? '★' : rank}
        </div>

        {/* Content */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <p style={{ fontSize: 13, color: isYours ? '#1D4ED8' : '#0F172A', lineHeight: 1.45, marginBottom: 6 }}
            className="line-clamp-2">
            {item.title}
            {isYours && <span style={{ marginLeft: 6, fontSize: 9, padding: '2px 6px', borderRadius: 4, background: '#BFDBFE', color: '#1D4ED8', fontWeight: 700 }}>YOURS</span>}
          </p>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <span style={{ fontSize: 11, fontWeight: 700, padding: '2px 8px', borderRadius: 6, background: soft, color, border: `1px solid ${color}30`, fontFamily: 'JetBrains Mono, monospace' }}>
              {item.title_score}/100
            </span>
            <span style={{ fontSize: 11, color: '#94A3B8', fontFamily: 'JetBrains Mono, monospace' }}>{item.title_len}/80 chars</span>
            {item.price != null && (
              <span style={{ fontSize: 12, fontWeight: 700, color: '#26a541', fontFamily: 'JetBrains Mono, monospace' }}>
                {item.price_raw || fmt(item.price)}
              </span>
            )}
            {item.condition && <span style={{ fontSize: 11, color: '#94A3B8' }}>{item.condition}</span>}
          </div>
        </div>

        <span style={{ color: '#CBD5E1', fontSize: 10, flexShrink: 0, marginTop: 4 }}>{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div style={{ padding: '0 16px 14px', borderTop: '1px solid rgba(15,23,42,0.06)' }}>
          <p style={{ fontSize: 12, color: '#64748B', lineHeight: 1.6, padding: '12px 0' }}>{item.title}</p>
          {item.url && (
            <a href={item.url} target="_blank" rel="noopener noreferrer"
              style={{ fontSize: 12, color: '#2874f0', fontWeight: 500 }}>
              View on eBay →
            </a>
          )}
        </div>
      )}
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   BENCHMARK TABLE
══════════════════════════════════════════════════════════════════ */
function BenchmarkTable({ competitors, yourTitle, yourScore }) {
  if (!competitors.length) return null

  const rows = yourTitle
    ? [{ title: yourTitle, title_score: yourScore ?? 0, title_len: yourTitle.length, isYours: true }, ...competitors]
    : competitors
  const sorted = [...rows].sort((a, b) => b.title_score - a.title_score)

  return (
    <div className="d-card" style={{ borderRadius: 16, padding: '24px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <div>
          <p className="section-label" style={{ marginBottom: 4 }}>Title Quality Benchmark</p>
          <p style={{ fontSize: 13, color: '#64748B' }}>Ranked by title score</p>
        </div>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {sorted.map((item, i) => (
          <CompetitorRow key={i} item={item} rank={i + 1} isYours={!!item.isYours}/>
        ))}
      </div>
      <p style={{ fontSize: 11, color: '#CBD5E1', marginTop: 16, paddingTop: 16, borderTop: '1px solid rgba(15,23,42,0.06)' }}>
        Title score based on: length (80-char target), year/make/model presence, keyword density
      </p>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   MAIN COMPONENT
══════════════════════════════════════════════════════════════════ */
export default function CompetitorPanel({ jobId, yourTitle, yourScore }) {
  const [status, setStatus] = useState('idle')
  const [data,   setData]   = useState(null)
  const [errMsg, setErrMsg] = useState('')

  async function fetchBenchmark() {
    setStatus('loading'); setErrMsg('')
    try {
      const token = localStorage.getItem('auth_token')
      const headers = { 'Content-Type': 'application/json' }
      if (token)   headers['Authorization'] = `Bearer ${token}`
      if (API_KEY) headers['X-API-Key']     = API_KEY

      const res = await fetch(`${API}/api/optimize/${jobId}/benchmark`, { headers })
      if (!res.ok) {
        const e = await res.json().catch(() => ({}))
        throw new Error(e.detail || `Server error ${res.status}`)
      }
      setData(await res.json())
      setStatus('done')
    } catch (err) {
      setErrMsg(err.message); setStatus('error')
    }
  }

  /* ── Idle ── */
  if (status === 'idle') return (
    <div className="d-card" style={{ borderRadius: 16, padding: '56px 32px', textAlign: 'center' }}>
      <div style={{ width: 56, height: 56, borderRadius: 16, background: '#EFF6FF', border: '1px solid #BFDBFE', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 20px', fontSize: 24 }}>
        📊
      </div>
      <h3 style={{ fontSize: 17, fontWeight: 700, color: '#0F172A', marginBottom: 8 }}>Competitor Intelligence</h3>
      <p style={{ fontSize: 13, color: '#64748B', lineHeight: 1.7, maxWidth: 360, margin: '0 auto 24px' }}>
        Search eBay for similar listings — compare prices, title quality scores, and discover the keywords your competitors are using.
      </p>
      <div style={{ display: 'flex', justifyContent: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 28 }}>
        {['Price range', 'Keyword gaps', 'Title ranking'].map(f => (
          <span key={f} style={{ fontSize: 11, padding: '4px 10px', borderRadius: 20, background: '#F8FAFC', color: '#64748B', border: '1px solid rgba(15,23,42,0.08)', fontWeight: 500 }}>{f}</span>
        ))}
      </div>
      <button onClick={fetchBenchmark} className="btn-primary" style={{ padding: '11px 28px', fontSize: 14 }}>
        Analyze Competition
      </button>
      <p style={{ fontSize: 11, color: '#94A3B8', marginTop: 12 }}>Uses 1 SerpApi credit · ~10 seconds</p>
    </div>
  )

  /* ── Loading ── */
  if (status === 'loading') return (
    <div className="d-card" style={{ borderRadius: 16, padding: '56px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20 }}>
      <div style={{ width: 48, height: 48, borderRadius: '50%', border: '3px solid #EFF6FF', borderTopColor: '#2874f0', animation: 'spin 0.8s linear infinite' }}/>
      <div style={{ textAlign: 'center' }}>
        <p style={{ fontSize: 14, fontWeight: 600, color: '#0F172A', marginBottom: 4 }}>Scanning eBay…</p>
        <p style={{ fontSize: 12, color: '#64748B' }}>Fetching competitor listings and price data</p>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {['Querying eBay for similar parts', 'Extracting price data', 'Analyzing title quality', 'Finding keyword gaps'].map((step, i) => (
          <div key={step} style={{ display: 'flex', alignItems: 'center', gap: 8, animation: `fadeIn 0.3s ease-out ${i * 0.5}s both` }}>
            <div style={{ width: 5, height: 5, borderRadius: '50%', background: '#2874f0', animation: 'pulseDot 1s ease-in-out infinite', animationDelay: `${i * 0.15}s` }}/>
            <span style={{ fontSize: 12, color: '#64748B' }}>{step}</span>
          </div>
        ))}
      </div>
    </div>
  )

  /* ── Error ── */
  if (status === 'error') return (
    <div className="d-card" style={{ borderRadius: 16, padding: '40px 32px', textAlign: 'center' }}>
      <p style={{ fontSize: 24, marginBottom: 12 }}>⚠️</p>
      <p style={{ fontSize: 14, fontWeight: 600, color: '#EF4444', marginBottom: 16 }}>{errMsg}</p>
      <button onClick={fetchBenchmark} className="btn-ghost" style={{ fontSize: 13 }}>Try again</button>
    </div>
  )

  const { competitors = [], price_intel, keyword_gaps = [], search_query } = data

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: '#0F172A', letterSpacing: '-0.02em' }}>Competitor Analysis</h2>
          <p style={{ fontSize: 12, color: '#94A3B8', marginTop: 3 }}>
            {competitors.length} similar listing{competitors.length !== 1 ? 's' : ''} found
            {search_query && <span> · "{search_query}"</span>}
          </p>
        </div>
        <button onClick={fetchBenchmark} className="btn-ghost" style={{ fontSize: 12 }}>↻ Refresh</button>
      </div>

      {price_intel && <PriceIntelligence intel={price_intel}/>}
      {keyword_gaps.length > 0 && <KeywordGaps gaps={keyword_gaps} yourTitle={yourTitle}/>}
      {competitors.length > 0 && <BenchmarkTable competitors={competitors} yourTitle={yourTitle} yourScore={yourScore}/>}
    </div>
  )
}
