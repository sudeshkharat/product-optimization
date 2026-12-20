import { useState, useEffect } from 'react'

const fillColor  = v => v >= 70 ? '#16a34a' : v >= 40 ? '#d97706' : '#dc2626'
const fillLight  = v => v >= 70 ? '#22c55e' : v >= 40 ? '#f59e0b' : '#ef4444'
const trackColor = '#dde1e7'
const statusLabel = v => v >= 80 ? 'Excellent' : v >= 60 ? 'Good' : v >= 40 ? 'Needs Work' : 'Poor'
const statusColors = v => v >= 60
  ? { bg: '#dcfce7', text: '#15803d' }
  : v >= 40
  ? { bg: '#fef3c7', text: '#b45309' }
  : { bg: '#fee2e2', text: '#b91c1c' }

// Vivid score colors for text — brighter than fillColor
const vividColor = v => v >= 70 ? '#16a34a' : v >= 40 ? '#d97706' : '#dc2626'

function TrendUp({ size = 12, color = 'currentColor' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color}
      strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>
      <polyline points="17 6 23 6 23 12"/>
    </svg>
  )
}
function TrendDown({ size = 12, color = 'currentColor' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color}
      strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 18 13.5 8.5 8.5 13.5 1 6"/>
      <polyline points="17 18 23 18 23 12"/>
    </svg>
  )
}
function ChevronDown() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="6 9 12 15 18 9"/>
    </svg>
  )
}
function AlertTriangleIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#d97706"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}>
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
      <line x1="12" y1="9" x2="12" y2="13"/>
      <line x1="12" y1="17" x2="12.01" y2="17"/>
    </svg>
  )
}
function SparkleIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2L9.5 9.5 2 12l7.5 2.5L12 22l2.5-7.5L22 12l-7.5-2.5z"/>
    </svg>
  )
}

/* ══════════════════════════════════════════════════════════════════
   GAUGE METER  (half-circle, dome upward)
══════════════════════════════════════════════════════════════════ */
function GaugeMeter({ score, prevScore }) {
  const W  = 300
  const H  = 174
  const cx = W / 2
  const cy = H - 8
  const r  = 128
  const sw = 22

  const halfCirc = Math.PI * r
  const lx = cx - r
  const rx = cx + r
  const arcPath = `M ${lx} ${cy} A ${r} ${r} 0 0 1 ${rx} ${cy}`

  const [fill,  setFill]  = useState(prevScore != null ? (prevScore / 100) * halfCirc : 0)
  const [dispN, setDispN] = useState(prevScore ?? 0)

  useEffect(() => {
    const tFill = setTimeout(() => setFill((score / 100) * halfCirc), 180)
    const start = Date.now(), dur = 1200, from = prevScore ?? 0
    const id = setInterval(() => {
      const p = Math.min((Date.now() - start) / dur, 1)
      setDispN(Math.round(from + (score - from) * (1 - Math.pow(1 - p, 3))))
      if (p >= 1) clearInterval(id)
    }, 16)
    return () => { clearTimeout(tFill); clearInterval(id) }
  }, [score])

  const capP = Math.min(fill / halfCirc, 1)
  const capθ = Math.PI + capP * Math.PI
  const capX = cx + r * Math.cos(capθ)
  const capY = cy + r * Math.sin(capθ)
  const capColor = fillColor(score)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0 }}>
      {/* Arc SVG — no text overlay, clean needle */}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ overflow: 'visible', display: 'block' }}>
        <defs>
          <linearGradient id="gauge-spectrum" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%"   stopColor="#960505"/>
            <stop offset="35%"  stopColor="#f57c00"/>
            <stop offset="65%"  stopColor="#f9a825"/>
            <stop offset="100%" stopColor="#129c03"/>
          </linearGradient>
          <linearGradient id="gauge-rim" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%"   stopColor="#e2e8f0"/>
            <stop offset="50%"  stopColor="#cbd5e1"/>
            <stop offset="100%" stopColor="#94a3b8"/>
          </linearGradient>
        </defs>

        {/* Metallic bezel */}
        <path d={arcPath} fill="none"
          stroke="url(#gauge-rim)" strokeWidth={sw + 14} strokeLinecap="round"
        />
        {/* Dim arc */}
        <path d={arcPath} fill="none"
          stroke="url(#gauge-spectrum)" strokeWidth={sw} strokeLinecap="round"
          opacity="0.50"
        />
        {/* Active fill */}
        <path d={arcPath} fill="none"
          stroke="url(#gauge-spectrum)" strokeWidth={sw} strokeLinecap="round"
          strokeDasharray={`${fill} ${halfCirc + 2}`}
          style={{ transition: 'stroke-dasharray 1.25s cubic-bezier(0.4,0,0.2,1)' }}
        />

        {/* Needle */}
        {fill > 4 && (() => {
          const tipX  = cx + (r - sw / 2 - 2) * Math.cos(capθ)
          const tipY  = cy + (r - sw / 2 - 2) * Math.sin(capθ)
          const tailX = cx + 18 * Math.cos(capθ + Math.PI)
          const tailY = cy + 18 * Math.sin(capθ + Math.PI)
          const perpX = Math.cos(capθ + Math.PI / 2)
          const perpY = Math.sin(capθ + Math.PI / 2)
          const pts = [
            `${tipX},${tipY}`,
            `${cx + perpX * 3},${cy + perpY * 3}`,
            `${tailX + perpX * 2},${tailY + perpY * 2}`,
            `${tailX - perpX * 2},${tailY - perpY * 2}`,
            `${cx - perpX * 3},${cy - perpY * 3}`,
          ].join(' ')
          return (
            <g style={{ transition: 'all 1.25s cubic-bezier(0.4,0,0.2,1)' }}>
              <polygon points={pts} fill="#374151" opacity="0.92"/>
              <circle cx={cx} cy={cy} r="7" fill="#e2e8f0" stroke="#94a3b8" strokeWidth="1.5"/>
              <circle cx={cx} cy={cy} r="3" fill="#475569"/>
            </g>
          )
        })()}

        <text x={lx - 10} y={cy + 20} fontSize="11" fill="#94a3b8" textAnchor="end"
          fontFamily="JetBrains Mono, monospace" fontWeight="600">0</text>
        <text x={rx + 10} y={cy + 20} fontSize="11" fill="#94a3b8" textAnchor="start"
          fontFamily="JetBrains Mono, monospace" fontWeight="600">100</text>
      </svg>

      {/* Score text — fully below the arc, never overlaps needle */}
      <div style={{ textAlign: 'center', marginTop: -4, pointerEvents: 'none' }}>
        <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'center', gap: 3 }}>
          <span style={{ fontSize: 58, fontWeight: 800, color: '#111', lineHeight: 1, letterSpacing: '-0.05em' }}>
            {dispN}
          </span>
          <span style={{ fontSize: 20, fontWeight: 400, color: '#9ca3af', marginBottom: 4 }}>
            /100
          </span>
        </div>
        <div style={{ fontSize: 13, fontWeight: 700, color: capColor, marginTop: 4, letterSpacing: '-0.01em' }}>
          {statusLabel(score)}
        </div>
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   AI ASSESSMENT BLOCK
══════════════════════════════════════════════════════════════════ */
function buildAssessment(scoreData, auditTrail) {
  const bd    = scoreData.breakdown ?? {}
  const sr    = scoreData.score_report ?? {}
  const score = Math.round(scoreData.health_score ?? 0)

  const reports = [sr.item_specs, sr.title, sr.description].filter(Boolean)
  if (reports.length > 0) {
    const joined = reports.slice(0, 2).join(' ')
    const potGain = Object.entries(bd).reduce((s, [k, v]) => {
      const maxes = { title: 30, item_specs: 30, description: 20, category: 20 }
      return s + Math.max((maxes[k] ?? 0) - (v?.score ?? 0), 0)
    }, 0)
    const potential = Math.min(score + potGain, 100)
    return { text: joined, potential: potGain > 5 ? potential : null }
  }

  const dims = [
    { key: 'item_specs', label: 'item specifics', pct: Math.round(((bd.item_specs?.score ?? 0) / 30) * 100) },
    { key: 'title',      label: 'title keywords', pct: Math.round(((bd.title?.score ?? 0) / 30) * 100) },
    { key: 'description',label: 'description',    pct: Math.round(((bd.description?.score ?? 0) / 20) * 100) },
  ].filter(d => d.pct < 60).sort((a, b) => a.pct - b.pct)

  if (dims.length === 0) {
    return { text: 'Your listing is well-optimized across all dimensions. Minor refinements can still improve visibility.', potential: null }
  }

  const issues = dims.slice(0, 2).map(d => d.label).join(' and ')
  const hasMpn = auditTrail?.mpn && !auditTrail.mpn.found

  let text = `Your listing is underperforming because ${issues} ${dims.length === 1 ? 'needs' : 'need'} improvement.`
  if (hasMpn) text += ' A valid Manufacturer Part Number is required to unlock spec enrichment.'

  const potGain = Object.entries(bd).reduce((s, [k, v]) => {
    const maxes = { title: 30, item_specs: 30, description: 20, category: 20 }
    return s + Math.max((maxes[k] ?? 0) - (v?.score ?? 0), 0)
  }, 0)
  const potential = Math.min(score + potGain, 100)

  return { text, potential: potGain > 5 ? potential : null }
}

/* ══════════════════════════════════════════════════════════════════
   DIM ROW  — compact horizontal row replacing the old card grid
══════════════════════════════════════════════════════════════════ */
function DimRow({ label, score, max, prevScore, issues, report, isLast }) {
  const pct     = Math.round((score / max) * 100)
  const color   = fillColor(pct)
  const st      = statusColors(pct)
  const delta   = prevScore != null ? score - prevScore : null
  const [animW, setAnimW] = useState(prevScore != null ? Math.round((prevScore / max) * 100) : 0)
  const [open,  setOpen]  = useState(false)
  const hasDetail = (issues?.length > 0) || !!report

  useEffect(() => {
    const t = setTimeout(() => setAnimW(pct), 380)
    return () => clearTimeout(t)
  }, [pct])

  return (
    <div style={{ borderBottom: isLast ? 'none' : '1px solid #f3f3f5' }}>
      <div
        onClick={() => hasDetail && setOpen(o => !o)}
        style={{
          display: 'flex', alignItems: 'center', gap: 14,
          padding: '13px 24px',
          cursor: hasDetail ? 'pointer' : 'default',
          transition: 'background 0.1s',
        }}
        onMouseEnter={e => { if (hasDetail) e.currentTarget.style.background = '#fafafa' }}
        onMouseLeave={e => { e.currentTarget.style.background = 'transparent' }}
      >
        {/* Label */}
        <div style={{ width: 130, flexShrink: 0, display: 'flex', alignItems: 'center', gap: 6 }}>
          <span style={{ fontSize: 13.5, fontWeight: 600, color: '#111', lineHeight: 1 }}>{label}</span>
          {delta != null && delta !== 0 && (
            <span style={{
              fontSize: 10, fontWeight: 700, padding: '1px 5px', borderRadius: 4,
              background: delta > 0 ? '#f0fdf4' : '#fef2f2',
              color: delta > 0 ? '#16a34a' : '#dc2626',
              display: 'flex', alignItems: 'center', gap: 2,
            }}>
              {delta > 0 ? <TrendUp size={8} color="#16a34a"/> : <TrendDown size={8} color="#dc2626"/>}
              {delta > 0 ? '+' : ''}{delta}
            </span>
          )}
        </div>

        {/* Progress bar */}
        <div style={{ flex: 1, height: 5, background: trackColor, borderRadius: 99, overflow: 'hidden' }}>
          <div style={{
            width: `${animW}%`, height: '100%',
            background: color, borderRadius: 99,
            transition: 'width 1.1s cubic-bezier(0.4,0,0.2,1)',
          }}/>
        </div>

        {/* Score pts */}
        <div style={{ width: 56, textAlign: 'right', flexShrink: 0 }}>
          <span style={{
            fontSize: 12.5, fontFamily: 'JetBrains Mono, monospace',
            fontWeight: 700, color: '#111', letterSpacing: '-0.02em',
          }}>
            {score}<span style={{ color: '#9ca3af', fontWeight: 400 }}>/{max}</span>
          </span>
        </div>

        {/* Status pill */}
        <div style={{ width: 92, flexShrink: 0 }}>
          <span style={{
            fontSize: 11, fontWeight: 600, padding: '3px 9px', borderRadius: 5,
            background: st.bg, color: st.text,
          }}>
            {statusLabel(pct)}
          </span>
        </div>

        {/* Expand indicator */}
        <div style={{
          width: 16, flexShrink: 0, display: 'flex', justifyContent: 'center',
          color: '#9ca3af',
          transform: open ? 'rotate(180deg)' : 'none',
          transition: 'transform 0.2s',
          opacity: hasDetail ? 1 : 0,
        }}>
          <ChevronDown/>
        </div>
      </div>

      {open && hasDetail && (
        <div style={{
          padding: '12px 24px 16px',
          background: '#fafafa',
          borderTop: '1px solid #f0f0f0',
        }}>
          {report && (
            <p style={{ fontSize: 12.5, color: '#374151', lineHeight: 1.7, marginBottom: issues?.length ? 10 : 0 }}>
              {report}
            </p>
          )}
          {issues?.map((issue, i) => {
            const [main, ...rest] = issue.split(' — ')
            return (
              <div key={i} style={{
                paddingTop: i > 0 || report ? 8 : 0,
                borderTop: (i > 0 || report) ? '1px solid #ebebeb' : 'none',
              }}>
                <p style={{ fontSize: 12.5, fontWeight: 600, color: '#d97706' }}>· {main}</p>
                {rest.length > 0 && (
                  <p style={{ fontSize: 11.5, color: '#6b7280', paddingLeft: 10, marginTop: 2, lineHeight: 1.55 }}>
                    {rest.join(' — ')}
                  </p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   CAPSULE BAR  — single animated status pill
══════════════════════════════════════════════════════════════════ */
function DimStat({ label, score, max, prevScore }) {
  const pct   = Math.round((score / max) * 100)
  const color = pct >= 70 ? '#15803d' : pct >= 40 ? '#b45309' : '#b91c1c'
  const delta = prevScore != null ? Math.round(((score - prevScore) / max) * 100) : null

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
      {/* Label */}
      <span style={{
        width: 130, flexShrink: 0,
        fontSize: 15, fontWeight: 700,
        color: '#0f172a',
        letterSpacing: '-0.02em',
        fontFamily: 'Inter, system-ui, sans-serif',
      }}>
        {label}
      </span>
      {/* Delta */}
      {delta != null && delta !== 0 && (
        <span style={{
          fontSize: 12, fontWeight: 700,
          color: delta > 0 ? '#15803d' : '#b91c1c',
          flexShrink: 0,
        }}>
          {delta > 0 ? '+' : ''}{delta}%
        </span>
      )}
      {/* Percentage */}
      <span style={{
        fontSize: 28, fontWeight: 900,
        fontFamily: 'JetBrains Mono, monospace',
        color, letterSpacing: '-0.04em', lineHeight: 1,
      }}>
        {pct}%
      </span>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   MAIN EXPORT
══════════════════════════════════════════════════════════════════ */
export default function ScoreSummary({ scoreData, auditTrail, lastRun }) {
  if (!scoreData) return null

  const { health_score, breakdown, score_report } = scoreData
  const overall     = Math.round(health_score)
  const scoreBefore = lastRun ? Math.round(lastRun.score_before?.health_score ?? overall) : null
  const prevBreak   = lastRun?.score_before?.breakdown ?? null
  const delta       = scoreBefore != null ? overall - scoreBefore : null
  const showDelta   = delta != null && scoreBefore !== overall

  const hasMpnWarning = auditTrail?.mpn && !auditTrail.mpn.found
  const { text: assessmentText, potential } = buildAssessment(scoreData, auditTrail)

  const dims = [
    { key: 'title',       label: 'Title Quality',  max: 30 },
    { key: 'item_specs',  label: 'Item Specifics',  max: 30 },
    { key: 'description', label: 'Description',     max: 20 },
    { key: 'category',    label: 'Category',        max: 20 },
  ]

  return (
    <div>

      {/* MPN warning banner */}
      {hasMpnWarning && (
        <div style={{
          display: 'flex', alignItems: 'flex-start', gap: 12,
          padding: '13px 18px',
          borderRadius: 10,
          background: 'linear-gradient(135deg, #fef3c7 0%, #fde68a 60%, #fcd34d22 100%)',
          border: '1px solid #f59e0b55',
          marginBottom: 24,
          boxShadow: '0 1px 4px rgba(245,158,11,0.12)',
        }}>
          {/* Icon */}
          <div style={{
            width: 32, height: 32, borderRadius: 8, flexShrink: 0,
            background: 'rgba(245,158,11,0.15)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}>
            <AlertTriangleIcon/>
          </div>

          {/* Text */}
          <div>
            <p style={{
              fontSize: 13.5, fontWeight: 700, letterSpacing: '-0.01em', lineHeight: 1,
              color: '#7c2d12',
              fontFamily: 'Inter, system-ui, sans-serif',
              marginBottom: 5,
            }}>
              No Valid MPN Found
            </p>
            <p style={{
              fontSize: 12.5, fontWeight: 450, lineHeight: 1.6, letterSpacing: '0.005em',
              color: '#92400e',
              fontFamily: 'Inter, system-ui, sans-serif',
            }}>
              {auditTrail.mpn.warning || 'OE/OEM and Interchange part numbers may be incomplete. Spec fill relied on title keywords and brand name only.'}
            </p>
          </div>
        </div>
      )}

      {/* Score delta capsule */}
      {showDelta && (
        <div style={{
          display: 'inline-flex', alignItems: 'center', gap: 6,
          padding: '5px 13px', borderRadius: 9999,
          background: delta > 0 ? '#f0fdf4' : '#fef2f2',
          border: `1px solid ${delta > 0 ? '#bbf7d0' : '#fecaca'}`,
          marginBottom: 16,
        }}>
          {delta > 0 ? <TrendUp size={11} color="#16a34a"/> : <TrendDown size={11} color="#dc2626"/>}
          <span style={{ fontSize: 12, fontWeight: 700, color: delta > 0 ? '#16a34a' : '#dc2626', fontFamily: 'JetBrains Mono, monospace' }}>
            {delta > 0 ? '+' : ''}{delta} pts
          </span>
          <span style={{ fontSize: 11, color: '#9ca3af' }}>{scoreBefore} → {overall}</span>
        </div>
      )}

      {/* Gauge + stats — centred */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 40, marginBottom: 24 }}>

        {/* LHS — Gauge */}
        <div style={{ flexShrink: 0 }}>
          <GaugeMeter score={overall} prevScore={scoreBefore}/>
        </div>

        {/* RHS — plain percentage list */}
        <div style={{
          display: 'flex', flexDirection: 'column',
          justifyContent: 'center', gap: 18,
        }}>
          {dims.map(({ key, label, max }) => (
            <DimStat
              key={key}
              label={label}
              score={breakdown[key]?.score ?? 0}
              max={max}
              prevScore={prevBreak?.[key]?.score ?? null}
            />
          ))}
        </div>
      </div>

      {/* AI Assessment — plain, no box */}
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
        <div style={{
          width: 22, height: 22, borderRadius: 6,
          background: '#111827', color: '#fff',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          flexShrink: 0, marginTop: 1,
        }}>
          <SparkleIcon/>
        </div>
        <div>
          <p style={{ fontSize: 13.5, color: '#374151', lineHeight: 1.75, margin: 0 }}>
            {assessmentText}
          </p>
          {potential && (
            <p style={{ fontSize: 12, color: '#6b7280', marginTop: 6 }}>
              Potential with full optimization —{' '}
              <span style={{ fontSize: 14, fontWeight: 800, fontFamily: 'JetBrains Mono, monospace', color: '#16a34a', letterSpacing: '-0.03em' }}>
                {potential}/100
              </span>
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
