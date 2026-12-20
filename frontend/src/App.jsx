import { useState, useRef, useEffect } from 'react'
import UrlInput from './components/UrlInput'
import ListingTable from './components/ListingTable'
import ScoreSummary from './components/ScoreSummary'
import ChatBot from './components/ChatBot'
import CompetitorPanel from './components/CompetitorPanel'
import AuthPage from './components/AuthPage'
import AdminPipelinePanel from './components/AdminPipelinePanel'

const API = import.meta.env.VITE_API_URL || ''
const SIDEBAR_W = 300

function authHeaders() {
  const token = localStorage.getItem('auth_token')
  const h = { 'Content-Type': 'application/json' }
  if (token) h['Authorization'] = `Bearer ${token}`
  return h
}

function scoreColor(v)     { return v >= 70 ? '#26a541' : v >= 40 ? '#ff9f00' : '#ff6161' }
function scoreColorSoft(v) { return v >= 70 ? '#e8f5e9' : v >= 40 ? '#fff8e1' : '#ffebee' }
function scoreLabel(v)     { return v >= 80 ? 'Elite' : v >= 60 ? 'Good' : v >= 40 ? 'Needs Work' : 'Poor' }

/* ══════════════════════════════════════════════════════════════════
   ICONS
══════════════════════════════════════════════════════════════════ */
const IC = {
  Plus: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
    </svg>
  ),
  BarChart: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
    </svg>
  ),
  Users: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/>
      <path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/>
    </svg>
  ),
  MessageSquare: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
    </svg>
  ),
  Download: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>
    </svg>
  ),
  LogOut: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
    </svg>
  ),
  Zap: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
    </svg>
  ),
  List: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/>
      <line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>
    </svg>
  ),
  Type: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="4 7 4 4 20 4 20 7"/><line x1="9" y1="20" x2="15" y2="20"/><line x1="12" y1="4" x2="12" y2="20"/>
    </svg>
  ),
  FileText: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/>
      <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
    </svg>
  ),
  Check: () => (
    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12"/>
    </svg>
  ),
  AlertCircle: () => (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
    </svg>
  ),
  AlertTriangle: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
      <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
    </svg>
  ),
  ExternalLink: () => (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/>
      <polyline points="15 3 21 3 21 9"/>
      <line x1="10" y1="14" x2="21" y2="3"/>
    </svg>
  ),
  Package: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="16.5" y1="9.4" x2="7.5" y2="4.21"/>
      <path d="M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 002 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
      <polyline points="3.27 6.96 12 12.01 20.73 6.96"/>
      <line x1="12" y1="22.08" x2="12" y2="12"/>
    </svg>
  ),
}

/* ══════════════════════════════════════════════════════════════════
   REVBOOST SPEEDOMETER LOGO  (shared across sidebar + chatbot)
══════════════════════════════════════════════════════════════════ */
// Gauge math: center cx=50,cy=48, r_track=38
// Track arc: 150°→30° clockwise (240° span, opens at bottom)
// Blue sweep: 150°→300° clockwise (150° span, needle at 300° = 1 o'clock)
function SpeedoIcon({ size = 48, uid = 'a' }) {
  const gBlue = `rbBlue_${uid}`, gFace = `rbFace_${uid}`
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id={gBlue} x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#1d4ed8"/>
          <stop offset="100%" stopColor="#60a5fa"/>
        </linearGradient>
        <radialGradient id={gFace} cx="50%" cy="44%" r="58%">
          <stop offset="0%" stopColor="#1e293b"/>
          <stop offset="100%" stopColor="#080f24"/>
        </radialGradient>
      </defs>

      {/* Outer double ring */}
      <circle cx="50" cy="48" r="44" stroke="#1a2a3a" strokeWidth="3.5" fill="none"/>
      <circle cx="50" cy="48" r="41" stroke="#334155" strokeWidth="1" fill="none"/>

      {/* Inner gauge face */}
      <circle cx="50" cy="48" r="38.5" fill={`url(#${gFace})`}/>

      {/* Gray gauge track (240° arc, large clockwise) */}
      <path d="M 17 67 A 38 38 0 1 1 83 67"
            stroke="#141f2e" strokeWidth="8" strokeLinecap="round" fill="none"/>
      <path d="M 17 67 A 38 38 0 1 1 83 67"
            stroke="#263447" strokeWidth="5.5" strokeLinecap="round" fill="none"/>

      {/* Blue speed sweep (150°→300°, 150° clockwise) */}
      <path d="M 17 67 A 38 38 0 0 1 69 15"
            stroke={`url(#${gBlue})`} strokeWidth="5.5" strokeLinecap="round" fill="none"/>

      {/* Major tick marks (9 evenly at 30° each) */}
      {/* 150°=start */ }<line x1="14" y1="68" x2="19" y2="65" stroke="#3d5068" strokeWidth="1.5"/>
      {/* 180°=9 o'clk */ }<line x1="8"  y1="48" x2="14" y2="48" stroke="#3d5068" strokeWidth="1.5"/>
      {/* 210°=10 o'clk */ }<line x1="14" y1="28" x2="19" y2="31" stroke="#3d5068" strokeWidth="1.5"/>
      {/* 240°=11 o'clk */ }<line x1="29" y1="12" x2="32" y2="17" stroke="#3d5068" strokeWidth="1.5"/>
      {/* 270°=12 o'clk */ }<line x1="50" y1="6"  x2="50" y2="12" stroke="#4f6580" strokeWidth="2"/>
      {/* 300°=1 o'clk  */ }<line x1="71" y1="12" x2="68" y2="17" stroke="#2563EB" strokeWidth="2.5"/>
      {/* 330°=2 o'clk  */ }<line x1="86" y1="28" x2="81" y2="31" stroke="#263447" strokeWidth="1.5"/>
      {/* 0°=3 o'clk    */ }<line x1="92" y1="48" x2="86" y2="48" stroke="#263447" strokeWidth="1.5"/>
      {/* 30°=end       */ }<line x1="86" y1="68" x2="81" y2="65" stroke="#263447" strokeWidth="1.5"/>

      {/* Subtle speed label dots at start/end */}
      <circle cx="13" cy="71" r="1.2" fill="#2a3d52"/>
      <circle cx="87" cy="71" r="1.2" fill="#2a3d52"/>

      {/* Needle — from tail at 120° to tip at 300° */}
      <line x1="47" y1="54" x2="66" y2="20"
            stroke={`url(#${gBlue})`} strokeWidth="2.8" strokeLinecap="round"/>

      {/* Center hub */}
      <circle cx="50" cy="48" r="6.5" fill="#080f24" stroke="#2563EB" strokeWidth="2.2"/>
      <circle cx="50" cy="48" r="2.5" fill="#93c5fd"/>
    </svg>
  )
}

/* ══════════════════════════════════════════════════════════════════
   SIDEBAR
══════════════════════════════════════════════════════════════════ */
function SidebarBrand() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
      {/* Logo card — visually elevated from sidebar background */}
      <div style={{
        borderRadius: 13, flexShrink: 0,
        background: 'linear-gradient(135deg, #0d2444 0%, #112038 100%)',
        border: '2px solid rgba(147,197,253,0.40)',
        boxShadow: '0 0 0 1px rgba(147,197,253,0.12), 0 0 18px rgba(37,99,235,0.40), inset 0 1px 0 rgba(255,255,255,0.06)',
        padding: 4,
      }}>
        <SpeedoIcon size={46} uid="sb"/>
      </div>
      <div>
        <div style={{ fontSize: 19, fontWeight: 800, color: '#fff', letterSpacing: '-0.02em', lineHeight: 1 }}>
          RevBoost<span style={{ color: '#60a5fa' }}>AI</span>
        </div>
        <div style={{ fontSize: 11, color: 'rgba(255,255,255,0.38)', fontWeight: 700, letterSpacing: '0.10em', textTransform: 'uppercase', marginTop: 3 }}>
          eBay Automotive
        </div>
      </div>
    </div>
  )
}

function NavItem({ icon, label, active, onClick, danger, muted, badge }) {
  const [hov, setHov] = useState(false)
  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        width: '100%', display: 'flex', alignItems: 'center', gap: 9,
        padding: '8px 11px', borderRadius: 6, border: 'none',
        background: active
          ? 'rgba(96,180,255,0.12)'
          : hov ? 'rgba(255,255,255,0.06)' : 'transparent',
        color: danger
          ? (hov ? '#f87171' : 'rgba(255,255,255,0.35)')
          : muted ? 'rgba(255,255,255,0.38)'
          : active ? '#93c5fd'
          : hov ? 'rgba(255,255,255,0.90)' : 'rgba(255,255,255,0.55)',
        fontSize: 16, fontWeight: active ? 600 : 400,
        cursor: 'pointer', transition: 'all 0.12s', textAlign: 'left',
        borderLeft: active ? '3px solid #60b4ff' : '3px solid transparent',
      }}
    >
      <span style={{
        color: danger
          ? (hov ? '#f87171' : 'rgba(255,255,255,0.28)')
          : active ? '#60b4ff'
          : hov ? 'rgba(255,255,255,0.70)' : 'rgba(255,255,255,0.30)',
        display: 'flex', flexShrink: 0,
        transition: 'color 0.12s',
      }}>
        {icon}
      </span>
      <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1 }}>
        {label}
      </span>
      {badge && (
        <span style={{
          fontSize: 12, fontWeight: 700, padding: '1px 6px', borderRadius: 3,
          background: '#2874f0', color: '#fff', flexShrink: 0,
        }}>
          {badge}
        </span>
      )}
    </button>
  )
}

function UsageMeter({ uses, limit, isAdmin }) {
  if (isAdmin) return (
    <div style={{ padding: '10px 14px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
        <div style={{ width: 7, height: 7, borderRadius: '50%', background: '#60a5fa', flexShrink: 0 }}/>
        <span style={{ fontSize: 14, color: '#60a5fa', fontWeight: 600 }}>Admin · Unlimited</span>
      </div>
    </div>
  )
  const used  = uses  ?? 0
  const total = limit ?? 3
  const left  = Math.max(total - used, 0)
  const pct   = Math.min((used / total) * 100, 100)
  const color = used >= total ? '#EF4444' : used >= total - 1 ? '#60a5fa' : '#10B981'
  return (
    <div style={{ padding: '10px 14px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 7 }}>
        <span style={{ fontSize: 12, color: 'rgba(255,255,255,0.35)', textTransform: 'uppercase', letterSpacing: '0.07em', fontWeight: 700 }}>
          Daily quota
        </span>
        <span style={{ fontSize: 13, color, fontFamily: 'JetBrains Mono, monospace', fontWeight: 700 }}>
          {used}/{total}
        </span>
      </div>
      <div style={{ height: 3, background: 'rgba(255,255,255,0.10)', borderRadius: 99, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: 99, transition: 'width 0.5s' }}/>
      </div>
      <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.30)', marginTop: 5 }}>
        {left} {left === 1 ? 'analysis' : 'analyses'} remaining today
      </p>
    </div>
  )
}

/* ── shared AI badge pill ── */
function AiBadge({ label }) {
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 3,
      fontSize: 9, fontWeight: 800, padding: '2px 8px', borderRadius: 20,
      background: 'linear-gradient(135deg, #080f24, #0f172a)',
      color: '#93c5fd', letterSpacing: '0.02em', whiteSpace: 'nowrap', flexShrink: 0,
      border: '1px solid rgba(147,197,253,0.25)',
    }}>
      ✨ {label}
    </span>
  )
}

/* ══════════════════════════════════════════════════════════════════
   OPTIMIZED LISTING CARD  (shows after optimization runs)
══════════════════════════════════════════════════════════════════ */
function OptimizedCard({ current, original, lastRun }) {
  if (!lastRun || !current || !original) return null

  const newTitle     = lastRun.optimized_title       || current.title
  const newDesc      = lastRun.optimized_description || current.description || ''
  const titleChanged = !!(lastRun.optimized_title && lastRun.optimized_title !== original.title)
  const descChanged  = !!(lastRun.optimized_description && lastRun.optimized_description !== original.description)
  const newlyFilled  = new Set(lastRun.newly_filled || [])

  const currentSpecs  = current.item_specs  ?? {}
  const originalSpecs = original.item_specs ?? {}

  const PRIORITY = ['Brand','Manufacturer','Condition','Year','Make','Model',
                    'Placement on Vehicle','OE/OEM Part Number','Manufacturer Part Number',
                    'MPN','Surface Finish','Color','Material','Type','Finish']
  const allKeys = Array.from(new Set([
    ...Object.keys(currentSpecs).filter(k => currentSpecs[k]),
    ...Object.keys(originalSpecs).filter(k => originalSpecs[k]),
  ]))
  const keySpecs = [
    ...PRIORITY.filter(k => allKeys.includes(k)),
    ...allKeys.filter(k => !PRIORITY.includes(k)),
  ].slice(0, 15)

  const scoreBefore = lastRun.score_before?.total_score ?? 0
  const scoreAfter  = lastRun.score_after?.total_score  ?? 0
  const gain        = scoreAfter - scoreBefore
  const cleanDesc   = newDesc.replace(/<[^>]*>/g, '').trim()

  const sectionLabel = {
    fontSize: 11, fontWeight: 700, color: '#64748b',
    textTransform: 'uppercase', letterSpacing: '0.07em',
  }

  return (
    <div style={{
      background: '#fff', borderRadius: 14,
      border: '1px solid #e2e8f0',
      overflow: 'hidden',
      boxShadow: '0 4px 28px rgba(0,0,0,0.08)',
    }}>

      {/* ── Header ── */}
      <div style={{
        padding: '14px 22px',
        background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%)',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ fontSize: 20, color: '#93c5fd', lineHeight: 1 }}>✦</span>
          <span style={{ fontSize: 15, fontWeight: 700, color: '#fff', fontFamily: 'Inter, sans-serif', letterSpacing: '-0.01em' }}>
            AI Enhanced Listing
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {gain > 0 && (
            <span style={{
              display: 'inline-flex', alignItems: 'center', gap: 5,
              background: 'linear-gradient(135deg, #080f24, #0f172a)',
              color: '#93c5fd', padding: '4px 13px', borderRadius: 20,
              fontSize: 12, fontWeight: 800, fontFamily: 'JetBrains Mono, monospace',
              border: '1px solid rgba(147,197,253,0.25)',
            }}>
              ▲ +{gain} pts &nbsp;{scoreBefore}→{scoreAfter}
            </span>
          )}
          <span style={{ fontSize: 11, color: 'rgba(255,255,255,0.45)', fontFamily: 'Inter, sans-serif' }}>
            Powered by <strong style={{ color: 'rgba(255,255,255,0.75)', fontWeight: 700 }}>ℛ RevBoost AI</strong>
          </span>
        </div>
      </div>

      <div style={{ padding: '22px 24px', display: 'flex', flexDirection: 'column', gap: 22 }}>

        {/* ── Title row ── */}
        <div style={{ display: 'flex', gap: 14 }}>
          {/* Original */}
          <div style={{
            flex: 1, padding: '12px 14px', borderRadius: 10,
            background: '#f8fafc', border: '1px solid #e2e8f0',
          }}>
            <p style={{ ...sectionLabel, marginBottom: 8 }}>Original Title</p>
            <p style={{
              fontSize: 14, fontWeight: 600, color: '#94a3b8', lineHeight: 1.5,
              fontFamily: 'Inter, sans-serif', textDecoration: titleChanged ? 'line-through' : 'none',
            }}>
              {original.title || '—'}
            </p>
          </div>

          {/* Optimized */}
          <div style={{
            flex: 1, padding: '12px 14px', borderRadius: 10,
            background: '#f1f5f9', border: '1.5px solid #cbd5e1',
            boxShadow: '0 0 0 3px rgba(148,163,184,0.12)',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 8 }}>
              <p style={{ ...sectionLabel }}>Optimized Title</p>
              <AiBadge label="AI Optimized" />
            </div>
            <p style={{
              fontSize: 16, fontWeight: 700, color: '#1e293b', lineHeight: 1.5,
              fontFamily: 'Inter, sans-serif',
            }}>
              {newTitle}
            </p>
          </div>
        </div>

        {/* ── Specs + Description row ── */}
        <div style={{ display: 'flex', gap: 18, alignItems: 'flex-start' }}>

          {/* Item Specifics */}
          {keySpecs.length > 0 && (
            <div style={{ flex: '0 0 56%' }}>
              <p style={{ ...sectionLabel, marginBottom: 10 }}>Item Specifics</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '9px 10px' }}>
                {keySpecs.map(key => {
                  const val   = currentSpecs[key] || originalSpecs[key] || '—'
                  const isNew = newlyFilled.has(key)
                  return (
                    <div key={key} style={{
                      padding: '8px 10px', borderRadius: 8,
                      background: isNew ? '#f1f5f9' : '#fff',
                      border: isNew ? '1.5px solid #cbd5e1' : '1px solid #e2e8f0',
                      boxShadow: isNew ? '0 0 0 3px rgba(148,163,184,0.12), 0 0 10px rgba(100,116,139,0.10)' : 'none',
                    }}>
                      <p style={{
                        fontSize: 10, fontWeight: 700, textTransform: 'uppercase',
                        letterSpacing: '0.05em', color: '#94a3b8', marginBottom: 3,
                        display: 'flex', alignItems: 'center', gap: 4,
                        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                      }}>
                        {isNew && <span style={{ fontSize: 14, lineHeight: 1, flexShrink: 0 }}>✨</span>}
                        {key}
                      </p>
                      <p style={{
                        fontSize: 12.5, fontWeight: isNew ? 700 : 500,
                        color: '#1e293b',
                        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                        lineHeight: 1.4,
                      }}>
                        {String(val)}
                      </p>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* Description */}
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 10 }}>
              <p style={{ ...sectionLabel }}>Description</p>
              {descChanged && <AiBadge label="AI Updated" />}
            </div>
            <div style={{
              border: descChanged ? '1.5px solid #cbd5e1' : '1px solid #e2e8f0',
              borderRadius: 10, background: descChanged ? '#f1f5f9' : '#f8fafc',
              boxShadow: descChanged ? '0 0 0 3px rgba(148,163,184,0.12)' : 'none',
              padding: '12px 14px',
            }}>
              <p style={{
                fontSize: 10, fontWeight: 700, textTransform: 'uppercase',
                letterSpacing: '0.05em', color: '#94a3b8', marginBottom: 8,
              }}>
                Description
              </p>
              <p style={{
                fontSize: 12.5, color: '#334155', lineHeight: 1.75,
                fontFamily: 'Inter, sans-serif',
                maxHeight: 260, overflowY: 'auto',
                whiteSpace: 'pre-wrap', wordBreak: 'break-word',
              }}>
                {cleanDesc || '—'}
              </p>
            </div>
          </div>

        </div>
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   LISTING CARD  (eBay-style)
══════════════════════════════════════════════════════════════════ */
function ListingCard({ current, original, activeUrl, lastRun }) {
  if (!current) return null

  const itemId = activeUrl?.match(/\/(?:itm|p)\/(\d+)/)?.[1]
  const specs  = current.item_specs ?? {}

  // Priority spec keys to surface
  const PRIORITY = ['Brand', 'Manufacturer', 'Condition', 'Year', 'Make', 'Model',
                    'Placement on Vehicle', 'OE/OEM Part Number', 'Manufacturer Part Number',
                    'MPN', 'Surface Finish', 'Color', 'Material']
  const allKeys  = Object.keys(specs).filter(k => specs[k] && String(specs[k]).trim())
  const keySpecs = [
    ...PRIORITY.filter(k => allKeys.includes(k)),
    ...allKeys.filter(k => !PRIORITY.includes(k)),
  ].slice(0, 12)

  const catArr  = Array.isArray(current.category) ? current.category : [current.category].filter(Boolean)
  const catStr  = catArr.join(' › ')

  return (
    <div style={{
      background: '#fff', borderRadius: 12,
      border: '1px solid #e4e4e7',
      overflow: 'hidden',
    }}>

      {/* Header strip */}
      <div style={{
        padding: '10px 20px',
        background: '#fafafa',
        borderBottom: '1px solid #f0f0f2',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      }}>
        <span className="section-label">Your Listing</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          {lastRun && (
            <span style={{
              display: 'inline-flex', alignItems: 'center', gap: 4,
              fontSize: 10, fontWeight: 700, padding: '3px 9px', borderRadius: 20,
              background: 'linear-gradient(135deg, #080f24, #0f172a)',
              color: '#93c5fd', letterSpacing: '0.04em', textTransform: 'uppercase',
              border: '1px solid rgba(147,197,253,0.25)',
            }}>
              <span style={{ fontSize: 9 }}>✨</span> AI Enhanced
            </span>
          )}
          {!lastRun && (
            <span style={{
              fontSize: 10, fontWeight: 700, padding: '3px 8px', borderRadius: 4,
              background: '#eff6ff', color: '#2563EB', border: '1px solid #bfdbfe',
              letterSpacing: '0.04em', textTransform: 'uppercase',
            }}>
              Audited
            </span>
          )}
          {itemId && (
            <a
              href={activeUrl} target="_blank" rel="noopener noreferrer"
              style={{
                display: 'flex', alignItems: 'center', gap: 4,
                fontSize: 11.5, color: '#2874f0', textDecoration: 'none', fontWeight: 600,
                fontFamily: 'JetBrains Mono, monospace', fontWeight: 500,
              }}
            >
              #{itemId} <IC.ExternalLink/>
            </a>
          )}
        </div>
      </div>

      {/* Body */}
      <div style={{ display: 'flex' }}>

        {/* Image */}
        <div style={{
          width: 210, flexShrink: 0,
          padding: 20,
          borderRight: '1px solid #E5E7EB',
          display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
        }}>
          {current.image ? (
            <img
              src={current.image}
              alt="Listing"
              referrerPolicy="no-referrer"
              style={{
                width: 170, height: 170,
                objectFit: 'contain',
                borderRadius: 12,
                border: '1px solid #E5E7EB',
                background: '#fff',
              }}
              onError={e => { e.currentTarget.style.display = 'none'; e.currentTarget.nextSibling.style.display = 'flex' }}
            />
          ) : null}
          <div style={{
            width: 170, height: 170,
            borderRadius: 12,
            background: '#F8FAFC',
            border: '1px solid #E5E7EB',
            display: current.image ? 'none' : 'flex',
            flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center',
            gap: 7,
          }}>
            <div style={{ fontSize: 22, fontWeight: 900, lineHeight: 1, letterSpacing: '-0.02em', userSelect: 'none' }}>
              <span style={{ color: '#E53935' }}>e</span>
              <span style={{ color: '#1565C0' }}>b</span>
              <span style={{ color: '#F9A825' }}>a</span>
              <span style={{ color: '#2E7D32' }}>y</span>
            </div>
            <span style={{ fontSize: 9.5, color: '#94A3B8', fontFamily: 'JetBrains Mono, monospace' }}>
              {itemId ? `#${itemId.slice(-8)}` : 'No image'}
            </span>
          </div>
        </div>

        {/* Details */}
        <div style={{ flex: 1, padding: '22px 28px' }}>

          {/* Title */}
          <h2 style={{
            fontSize: 20, fontWeight: 700, color: '#0F172A',
            lineHeight: 1.5, marginBottom: 12,
            display: '-webkit-box', WebkitLineClamp: 3,
            WebkitBoxOrient: 'vertical', overflow: 'hidden',
          }}>
            {current.title || 'Untitled Listing'}
          </h2>

          {/* Category breadcrumb */}
          {catStr && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 16 }}>
              <span style={{ fontSize: 11, fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.07em' }}>
                Category
              </span>
              <span style={{ fontSize: 13, color: '#1E293B', fontWeight: 500 }}>{catStr}</span>
            </div>
          )}

          {/* Key specs grid */}
          {keySpecs.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '10px 14px' }}>
              {keySpecs.map(k => {
                const isAI = lastRun?.newly_filled?.includes(k)
                return (
                  <div key={k} style={{
                    display: 'flex', flexDirection: 'column', gap: 3, minWidth: 0,
                    padding: isAI ? '7px 10px' : '0',
                    borderRadius: isAI ? 8 : 0,
                    background: isAI ? '#f1f5f9' : 'transparent',
                    border: isAI ? '1.5px solid #cbd5e1' : 'none',
                    boxShadow: isAI ? '0 0 0 3px rgba(148,163,184,0.12), 0 0 10px rgba(100,116,139,0.10)' : 'none',
                    transition: 'all 0.3s',
                  }}>
                    <span style={{
                      fontSize: 12, fontWeight: 700,
                      textTransform: 'uppercase', letterSpacing: '0.05em',
                      overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                      color: isAI ? '#475569' : '#64748B',
                      display: 'flex', alignItems: 'center', gap: 4,
                    }}>
                      {isAI && <span style={{ fontSize: 13, flexShrink: 0 }}>✨</span>}
                      {k}
                    </span>
                    <span style={{
                      fontSize: 15, fontWeight: isAI ? 700 : 600,
                      color: '#0F172A',
                      overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                    }}>
                      {String(specs[k])}
                    </span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   OPTIMIZE ENGINE  — ranked opportunities list
══════════════════════════════════════════════════════════════════ */
function OptimizeEngine({ scoreData, optimizing, lastRun, activePanel, onOptimize, onExport, jobId, isAdmin }) {
  if (!scoreData) return null

  const currentScore   = Math.round(scoreData.health_score ?? 0)
  const scoreBefore    = lastRun ? Math.round(lastRun.score_before?.health_score ?? 0) : null
  const scoreAfter     = lastRun ? Math.round(lastRun.score_after?.health_score  ?? 0) : null

  const isAdminActive = activePanel === 'admin'
  const btnBase = {
    flex: 1,
    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10,
    padding: '14px 22px', borderRadius: 12,
    fontFamily: 'Inter, system-ui, sans-serif',
    fontWeight: 700, fontSize: 14, letterSpacing: '-0.01em',
    transition: 'all 0.2s', cursor: 'pointer',
  }

  const isOptActive = activePanel === 'optimize'
  const isChatActive = activePanel === 'chat'

  return (
    <div style={{
      background: '#fff', border: '1px solid #e4e4e7', borderRadius: 14,
      padding: '20px 24px',
    }}>

      {/* Cached-state notice strip */}
      {!jobId && (
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '8px 14px', borderRadius: 9, marginBottom: 14,
          background: '#eff6ff', border: '1px solid #bfdbfe',
        }}>
          <span style={{ fontSize: 13, color: '#1d4ed8', fontWeight: 600 }}>
            📋 Restored from history — Optimize &amp; Chat require a fresh analysis
          </span>
          <button
            onClick={() => onOptimize('reanalyze')}
            style={{
              fontSize: 12, fontWeight: 700, color: '#2563EB',
              background: '#fff', border: '1px solid #93c5fd',
              borderRadius: 20, padding: '4px 12px', cursor: 'pointer',
              flexShrink: 0,
            }}
          >
            Re-analyze ↻
          </button>
        </div>
      )}

      {/* Buttons row */}
      <div style={{ display: 'flex', gap: 12, alignItems: 'stretch' }}>

        {/* ✦ Optimize Full Listing */}
        <button
          onClick={() => !optimizing && onOptimize('full')}
          disabled={optimizing}
          style={{
            ...btnBase,
            background: optimizing
              ? '#f3f4f6'
              : isOptActive
                ? 'linear-gradient(135deg, #2563EB, #3B82F6)'
                : '#ffffff',
            color: optimizing ? '#9ca3af' : isOptActive ? '#ffffff' : '#1d4ed8',
            border: optimizing
              ? '1.5px solid #e2e8f0'
              : isOptActive
                ? '1.5px solid #1d4ed8'
                : '1.5px solid #93c5fd',
            boxShadow: optimizing
              ? 'none'
              : isOptActive
                ? '0 2px 10px rgba(37,99,235,0.35)'
                : '0 1px 4px rgba(37,99,235,0.08)',
          }}
          onMouseEnter={e => {
            if (!optimizing && !isOptActive) {
              e.currentTarget.style.background = '#eff6ff'
              e.currentTarget.style.borderColor = '#60a5fa'
              e.currentTarget.style.boxShadow = '0 1px 6px rgba(37,99,235,0.15)'
            }
          }}
          onMouseLeave={e => {
            if (!optimizing && !isOptActive) {
              e.currentTarget.style.background = '#ffffff'
              e.currentTarget.style.borderColor = '#93c5fd'
              e.currentTarget.style.boxShadow = '0 1px 4px rgba(37,99,235,0.08)'
            }
          }}
        >
          {optimizing ? (
            <>
              <span style={{
                width: 15, height: 15, borderRadius: '50%',
                border: '2px solid rgba(0,0,0,0.1)', borderTopColor: '#2563EB',
                animation: 'spin 0.75s linear infinite', display: 'block', flexShrink: 0,
              }}/>
              Optimizing…
            </>
          ) : (
            <>
              <span style={{ fontSize: 17, lineHeight: 1 }}>✦</span>
              Optimize Full Listing
            </>
          )}
        </button>

        {/* 💬 Chat with RevBoost AI */}
        <button
          onClick={() => !optimizing && onOptimize('chat')}
          disabled={optimizing}
          style={{
            ...btnBase,
            background: optimizing
              ? '#f3f4f6'
              : isChatActive
                ? 'linear-gradient(135deg, #2563EB, #3B82F6)'
                : '#ffffff',
            color: optimizing ? '#9ca3af' : isChatActive ? '#ffffff' : '#1d4ed8',
            border: optimizing
              ? '1.5px solid #e2e8f0'
              : isChatActive
                ? '1.5px solid #1d4ed8'
                : '1.5px solid #93c5fd',
            boxShadow: optimizing
              ? 'none'
              : isChatActive
                ? '0 2px 10px rgba(37,99,235,0.35)'
                : '0 1px 4px rgba(37,99,235,0.08)',
            opacity: optimizing ? 0.5 : 1,
          }}
          onMouseEnter={e => {
            if (!optimizing && !isChatActive) {
              e.currentTarget.style.background = '#eff6ff'
              e.currentTarget.style.borderColor = '#60a5fa'
              e.currentTarget.style.boxShadow = '0 1px 6px rgba(37,99,235,0.15)'
            }
          }}
          onMouseLeave={e => {
            if (!optimizing && !isChatActive) {
              e.currentTarget.style.background = '#ffffff'
              e.currentTarget.style.borderColor = '#93c5fd'
              e.currentTarget.style.boxShadow = '0 1px 4px rgba(37,99,235,0.08)'
            }
          }}
        >
          <span style={{ fontSize: 17, lineHeight: 1 }}>💬</span>
          Chat with RevBoost AI
        </button>

        {/* Export */}
        <button onClick={onExport} className="btn-ghost" style={{ fontSize: 13, padding: '0 18px', gap: 6, flexShrink: 0 }}>
          <IC.Download/> Export
        </button>

        {/* 🔬 Admin Debug (admin only) */}
        {isAdmin && (
          <button
            onClick={() => onOptimize(isAdminActive ? null : 'admin')}
            style={{
              ...btnBase, flex: 'none', padding: '14px 18px',
              background: isAdminActive ? 'linear-gradient(135deg, #1e3a5f, #1d4ed8)' : '#f8faff',
              color: isAdminActive ? '#93c5fd' : '#1d4ed8',
              border: isAdminActive ? '1.5px solid #1d4ed8' : '1.5px solid #bfdbfe',
              boxShadow: isAdminActive ? '0 2px 10px rgba(37,99,235,0.25)' : '0 1px 4px rgba(37,99,235,0.06)',
            }}
          >
            <span style={{ fontSize: 15 }}>🔬</span>
          </button>
        )}
      </div>

      {/* Last run result strip */}
      {lastRun && (
        <div style={{
          marginTop: 16, paddingTop: 16, borderTop: '1px solid #f0f0f2',
          display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap',
        }}>
          <span style={{ fontSize: 12, color: '#6b7280' }}>
            Last optimization: <span style={{ color: '#111', fontWeight: 600, textTransform: 'capitalize' }}>{lastRun.selection}</span>
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6, fontFamily: 'JetBrains Mono, monospace', fontSize: 14, fontWeight: 700 }}>
            <span style={{ color: scoreColor(scoreBefore) }}>{scoreBefore}</span>
            <svg width="16" height="9" viewBox="0 0 16 9" fill="none">
              <path d="M0 4.5h13M9 1.5l4 3-4 3" stroke="#d1d5db" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
            <span style={{ color: scoreColor(scoreAfter) }}>{scoreAfter}</span>
          </span>
          {lastRun.newly_filled?.length > 0 && (
            <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 10px', borderRadius: 6, background: '#f0fdf4', color: '#16a34a' }}>
              ✓ {lastRun.newly_filled.length} specs filled
            </span>
          )}
          {lastRun.optimized_title && (
            <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 10px', borderRadius: 6, background: '#eff6ff', color: '#2563eb' }}>
              ✓ Title optimized
            </span>
          )}
          {lastRun.optimized_description && (
            <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 10px', borderRadius: 6, background: '#f5f3ff', color: '#7c3aed' }}>
              ✓ Description rewritten
            </span>
          )}
        </div>
      )}
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   PROGRESS FEED
══════════════════════════════════════════════════════════════════ */
const ANALYSIS_STEPS = [
  { id: 'fetch',    label: 'Fetching eBay listing data',        delay: 0    },
  { id: 'extract',  label: 'Extracting item specifics',         delay: 1500 },
  { id: 'category', label: 'Running FAISS category match',      delay: 3500 },
  { id: 'score',    label: 'Scoring title, specs, description', delay: 6000 },
  { id: 'report',   label: 'Generating AI recommendations',     delay: 9000 },
]

function ProgressFeed({ url }) {
  const [stepLabel, setStepLabel] = useState('Fetching listing data…')
  const [stepIdx,   setStepIdx]   = useState(0)

  const steps = [
    { label: 'Fetching listing data…'       },
    { label: 'Extracting item specifics…'   },
    { label: 'Running category match…'      },
    { label: 'Scoring title & description…' },
    { label: 'Generating recommendations…'  },
  ]

  useEffect(() => {
    const delays = [0, 1500, 3500, 6000, 9000]
    const timers = delays.map((d, i) => setTimeout(() => { setStepLabel(steps[i].label); setStepIdx(i) }, d))
    return () => timers.forEach(clearTimeout)
  }, [])

  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      animation: 'fadeIn 0.4s ease-out both', gap: 0,
    }}>

      {/* Glow backdrop */}
      <div style={{
        position: 'absolute', width: 320, height: 320, borderRadius: '50%',
        background: 'radial-gradient(circle, rgba(37,99,235,0.10) 0%, transparent 70%)',
        pointerEvents: 'none',
      }}/>

      {/* Rings + Logo */}
      <div style={{ position: 'relative', width: 160, height: 160, marginBottom: 40 }}>
        {/* Outer pulse ring */}
        <div style={{
          position: 'absolute', inset: -16, borderRadius: '50%',
          border: '2px solid rgba(37,99,235,0.15)',
          animation: 'pulseDot 2s ease-in-out infinite',
        }}/>
        {/* Outer spin ring */}
        <div style={{
          position: 'absolute', inset: 0, borderRadius: '50%',
          border: '4px solid #E5E7EB',
          borderTopColor: '#2563EB',
          borderRightColor: '#3B82F6',
          animation: 'spin 1s linear infinite',
        }}/>
        {/* Inner counter-ring */}
        <div style={{
          position: 'absolute', inset: 14, borderRadius: '50%',
          border: '2.5px solid rgba(59,130,246,0.25)',
          borderBottomColor: '#2563EB',
          animation: 'spin 1.6s linear infinite reverse',
        }}/>
        {/* Logo */}
        <div style={{
          position: 'absolute', inset: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <svg width="80" height="80" viewBox="0 0 48 48" fill="none"
            style={{ borderRadius: 14, boxShadow: '0 0 0 2px rgba(96,180,255,0.6), 0 0 32px 8px rgba(37,99,235,0.45), 0 0 60px 16px rgba(37,99,235,0.20)' }}>
            <rect width="48" height="48" rx="12" fill="#080f24"/>
            <rect width="48" height="48" rx="12" fill="none" stroke="rgba(147,197,253,0.35)" strokeWidth="1.5"/>
            <circle cx="24" cy="24" r="21" fill="url(#pfGlow2)"/>
            <polygon fill="none" stroke="url(#pfRing2)" strokeWidth="2.2" strokeLinejoin="round"
              points="45.9,22.1 45.9,25.9 43.4,25.7 41.7,32.2 43.9,33.3 42.0,36.6 40.0,35.2 35.2,40.0 36.6,42.0 33.3,43.9 32.2,41.7 25.7,43.4 25.9,45.9 22.1,45.9 22.3,43.4 15.8,41.7 14.7,43.9 11.4,42.0 12.8,40.0 8.0,35.2 6.0,36.6 4.1,33.3 6.3,32.2 4.6,25.7 2.1,25.9 2.1,22.1 4.6,22.3 6.3,15.8 4.1,14.7 6.0,11.4 8.0,12.8 12.8,8.0 11.4,6.0 14.7,4.1 15.8,6.3 22.3,4.6 22.1,2.1 25.9,2.1 25.7,4.6 32.2,6.3 33.3,4.1 36.6,6.0 35.2,8.0 40.0,12.8 42.0,11.4 43.9,14.7 41.7,15.8 43.4,22.3"/>
            <circle cx="24" cy="24" r="16" fill="none" stroke="url(#pfRing2)" strokeWidth="1.5" opacity="0.9"/>
            <text x="25" y="32" textAnchor="middle" fill="white" fontSize="24" fontWeight="900" fontFamily="Segoe UI, system-ui, sans-serif">R</text>
            <defs>
              <linearGradient id="pfRing2" x1="2" y1="2" x2="46" y2="46" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#93c5fd"/><stop offset="100%" stopColor="#38bdf8"/>
              </linearGradient>
              <radialGradient id="pfGlow2" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.90"/>
                <stop offset="100%" stopColor="#1d4ed8" stopOpacity="0"/>
              </radialGradient>
            </defs>
          </svg>
        </div>
      </div>

      {/* Step label */}
      <p style={{ fontSize: 20, fontWeight: 700, color: '#111827', marginBottom: 10, letterSpacing: '-0.02em', textAlign: 'center' }}>
        {stepLabel}
      </p>

      {/* Step dots */}
      <div style={{ display: 'flex', gap: 6, marginBottom: 20 }}>
        {steps.map((_, i) => (
          <div key={i} style={{
            width: i === stepIdx ? 20 : 7, height: 7,
            borderRadius: 9999,
            background: i <= stepIdx ? '#2563EB' : '#E5E7EB',
            transition: 'all 0.4s ease',
          }}/>
        ))}
      </div>

      {/* URL */}
      <p style={{
        fontSize: 12, fontWeight: 500, color: '#9ca3af',
        fontFamily: 'JetBrains Mono, monospace',
        maxWidth: 480, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        textAlign: 'center',
      }}>
        {url}
      </p>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   TAB BAR
══════════════════════════════════════════════════════════════════ */
const TABS = [
  { id: 'audit',       label: 'Audit & Fields', icon: <IC.BarChart/>      },
  { id: 'competitors', label: 'Competitors',    icon: <IC.Users/>         },
  { id: 'chat',        label: 'AI Assistant',   icon: <IC.MessageSquare/> },
]

function TabBar({ active, onChange }) {
  return (
    <div style={{
      display: 'flex',
      background: '#ffffff',
      border: '1px solid #e4e4e7',
      borderRadius: 10,
      padding: '4px',
      gap: 2,
    }}>
      {TABS.map(t => (
        <button key={t.id} onClick={() => onChange(t.id)}
          style={{
            display: 'flex', alignItems: 'center', gap: 7,
            padding: '8px 16px', fontSize: 13,
            fontWeight: active === t.id ? 600 : 400,
            border: 'none', cursor: 'pointer', transition: 'all 0.15s',
            borderRadius: 7,
            background: active === t.id ? '#111' : 'transparent',
            color: active === t.id ? '#fff' : '#6b7280',
          }}>
          <span style={{ color: active === t.id ? '#fff' : '#9ca3af', display: 'flex' }}>
            {t.icon}
          </span>
          {t.label}
        </button>
      ))}
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   SCORE BADGE (top bar)
══════════════════════════════════════════════════════════════════ */
function ScoreBadge({ scoreData }) {
  if (!scoreData) return null
  const score  = Math.round(scoreData.health_score ?? 0)
  const color  = score >= 70 ? '#16a34a' : score >= 40 ? '#2563EB' : '#dc2626'
  const bg     = score >= 70 ? '#f0fdf4' : score >= 40 ? '#eff6ff' : '#fef2f2'
  const border = score >= 70 ? '#bbf7d0' : score >= 40 ? '#bfdbfe' : '#fecaca'
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 6,
      padding: '4px 10px', borderRadius: 7,
      background: bg, border: `1px solid ${border}`,
    }}>
      <span style={{ fontSize: 10, color, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Score</span>
      <span style={{
        fontSize: 14, fontWeight: 800,
        fontFamily: 'JetBrains Mono, monospace', color, letterSpacing: '-0.02em',
      }}>
        {score}<span style={{ fontSize: 11, color, opacity: 0.6, fontWeight: 500 }}>/100</span>
      </span>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   HISTORY ITEM  (sidebar)
══════════════════════════════════════════════════════════════════ */
function HistoryItem({ entry, active, onClick }) {
  const scoreCol = entry.score >= 70 ? '#4ade80' : entry.score >= 40 ? '#60a5fa' : '#f87171'
  const scoreBg  = entry.score >= 70 ? 'rgba(74,222,128,0.15)' : entry.score >= 40 ? 'rgba(96,165,250,0.15)' : 'rgba(248,113,113,0.15)'
  return (
    <button onClick={onClick} style={{
      display: 'flex', alignItems: 'center', gap: 10,
      padding: '8px 10px', width: '100%', border: 'none',
      background: active ? 'rgba(255,255,255,0.10)' : 'transparent',
      borderRadius: 8, cursor: 'pointer', textAlign: 'left',
      transition: 'background 0.15s',
    }}
    onMouseEnter={e => { if (!active) e.currentTarget.style.background = 'rgba(255,255,255,0.06)' }}
    onMouseLeave={e => { if (!active) e.currentTarget.style.background = 'transparent' }}
    >
      <div style={{
        width: 40, height: 40, borderRadius: 9, flexShrink: 0,
        background: scoreBg,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: 13, fontWeight: 800, color: scoreCol,
        fontFamily: 'JetBrains Mono, monospace',
      }}>
        {entry.score}
      </div>
      <div style={{ minWidth: 0, flex: 1 }}>
        <p style={{
          fontSize: 13, fontWeight: 600, color: '#cbd5e1',
          fontFamily: 'JetBrains Mono, monospace', letterSpacing: '0.02em',
          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        }}>
          #{entry.itemId}
        </p>
        <p style={{
          fontSize: 12, color: '#94a3b8', fontWeight: 400,
          overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', marginTop: 2,
        }}>
          {entry.title?.slice(0, 32) || 'eBay Listing'}
        </p>
      </div>
    </button>
  )
}

/* ══════════════════════════════════════════════════════════════════
   MAIN APP
══════════════════════════════════════════════════════════════════ */
export default function App() {
  const [authUser,    setAuthUser]    = useState(null)
  const [authLoading, setAuthLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('auth_token')
    if (!token) { setAuthLoading(false); return }
    fetch(`${API}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data) setAuthUser(data); else localStorage.removeItem('auth_token') })
      .catch(() => localStorage.removeItem('auth_token'))
      .finally(() => setAuthLoading(false))
  }, [])

  function handleAuth(userData) { setAuthUser(userData) }
  function handleLogout() { localStorage.removeItem('auth_token'); setAuthUser(null); handleReset() }

  const [phase,      setPhase]      = useState('input')
  const [errorMsg,   setErrorMsg]   = useState('')
  const [activeUrl,  setActiveUrl]  = useState('')
  const [jobId,      setJobId]      = useState(null)
  const [optimizing, setOptimizing] = useState(false)
  const [activePanel, setActivePanel] = useState(null) // 'optimize' | 'chat' | null
  const [original,   setOriginal]   = useState(null)
  const [current,    setCurrent]    = useState(null)
  const [scoreData,  setScoreData]  = useState(null)
  const [auditTrail, setAuditTrail] = useState(null)
  const [lastRun,    setLastRun]    = useState(null)
  const [history,    setHistory]    = useState(() => {
    try { return JSON.parse(localStorage.getItem('revboost_history') || '[]') } catch { return [] }
  })
  const esRef      = useRef(null)
  const listingRef = useRef(null)   // holds listing during SSE so scored event can cache it

  async function handleSubmit(url) {
    setPhase('fetching')
    setOriginal(null); setCurrent(null); setScoreData(null)
    setErrorMsg(''); setActiveUrl(url); setJobId(null)
    setAuditTrail(null); setLastRun(null); setActivePanel(null)
    try {
      const res = await fetch(`${API}/api/optimize`, {
        method: 'POST', headers: authHeaders(), body: JSON.stringify({ url }),
      })
      if (res.status === 429) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || 'Daily limit reached.') }
      if (res.status === 401) { localStorage.removeItem('auth_token'); setAuthUser(null); throw new Error('Session expired.') }
      if (!res.ok) { let m = `Server error (${res.status})`; try { const e = await res.json(); m = e.detail || m } catch {}; throw new Error(m) }
      const { job_id } = await res.json()
      setJobId(job_id)
      setAuthUser(prev => prev ? { ...prev, uses_today: (prev.uses_today ?? 0) + 1 } : prev)
      const es = new EventSource(`${API}/api/optimize/${job_id}/stream?token=${localStorage.getItem('auth_token')}`)
      esRef.current = es
      es.onmessage = (e) => {
        const event = JSON.parse(e.data)
        if (event.type === 'progress') {
          const { step, data } = event
          if (step === 'extract' && data?.title) {
            const listing = { title: data.title, category: data.categories, description: data.description, item_specs: data.item_specs ?? {}, image: data.image || data.images?.[0] || data.gallery_url || data.thumbnail || null }
            listingRef.current = listing
            setOriginal(listing); setCurrent(listing); setPhase('table')
            // Patch title into history entry
            const mid = url.match(/\/(?:itm|p)\/(?:[^/?#]+\/)?(\d{6,})/)?.[1]
            if (mid) setHistory(prev => prev.map(h => h.itemId === mid ? { ...h, title: data.title } : h))
          }
        } else if (event.type === 'scored') {
          es.close()
          const { audit_trail, ...score } = event.data
          setScoreData(score)
          if (audit_trail) setAuditTrail(audit_trail)
          // Save to sidebar history
          const mid = url.match(/\/(?:itm|p)\/(?:[^/?#]+\/)?(\d{6,})/)?.[1]
          if (mid) {
            setHistory(prev => {
              const entry = { itemId: mid, title: listingRef.current?.title || '', score: Math.round(score.health_score ?? 0), url, timestamp: Date.now() }
              const next = [entry, ...prev.filter(h => h.itemId !== mid)].slice(0, 12)
              localStorage.setItem('revboost_history', JSON.stringify(next))
              return next
            })
            // ── Cache full listing state so history clicks restore instantly ──
            try {
              const cacheEntry = {
                current: listingRef.current,
                original: listingRef.current,
                scoreData: score,
                auditTrail: audit_trail || null,
                lastRun: null,
              }
              localStorage.setItem(`rb_listing_${mid}`, JSON.stringify(cacheEntry))
            } catch {}
          }
        } else if (event.type === 'error') {
          es.close(); setErrorMsg(event.message || 'Error.'); setPhase('error')
        }
      }
      es.onerror = () => { es.close(); setErrorMsg('Lost connection to server.'); setPhase('error') }
    } catch (err) { setErrorMsg(err.message); setPhase('error') }
  }

  async function handleOptimize(sel) {
    // Re-analyze from cached state
    if (sel === 'reanalyze' || (!jobId && sel !== 'chat' && sel !== 'admin')) {
      if (activeUrl) handleSubmit(activeUrl)
      return
    }
    if (!jobId && sel !== 'admin') return
    // Navigate to admin debug panel
    if (sel === 'admin') { setActivePanel('admin'); return }
    if (sel === null)    { setActivePanel(null);    return }
    // Navigate to chat tab if user clicked Ask AI
    if (sel === 'chat') { setActivePanel('chat'); return }
    // If results already exist, just switch panel — don't re-run
    if (sel === 'full' && lastRun) { setActivePanel('optimize'); return }
    setOptimizing(true)
    try {
      const res = await fetch(`${API}/api/optimize/${jobId}/run`, {
        method: 'POST', headers: authHeaders(), body: JSON.stringify({ selection: sel }),
      })
      if (!res.ok) { let m = `Server error (${res.status})`; try { const e = await res.json(); m = e.detail || m } catch {}; throw new Error(m) }
      const es = new EventSource(`${API}/api/optimize/${jobId}/run/stream?token=${localStorage.getItem('auth_token')}`)
      esRef.current = es
      es.onmessage = (e) => {
        const event = JSON.parse(e.data)
        if (event.type === 'result') {
          es.close(); setOptimizing(false)
          const d = event.data
          setCurrent(prev => ({
            ...prev,
            title:       d.optimized_title       ?? prev.title,
            description: d.optimized_description ?? prev.description,
            category:    d.matched_category      ?? prev.category,
            item_specs:  d.item_specs_enriched   ?? prev.item_specs,
          }))
          setScoreData(d.score_after)
          if (d.audit_trail) setAuditTrail(d.audit_trail)
          const newLastRun = {
            selection:             d.selection,
            score_before:          d.score_before,
            score_after:           d.score_after,
            newly_filled:          d.fill_summary?.newly_filled ?? [],
            optimized_title:       d.optimized_title       || null,
            optimized_description: d.optimized_description || null,
          }
          setLastRun(newLastRun)
          // ── Persist lastRun to listing cache ──
          const _mid = activeUrl.match(/\/(?:itm|p)\/(?:[^/?#]+\/)?(\d{6,})/)?.[1]
          if (_mid) {
            try {
              const prev = JSON.parse(localStorage.getItem(`rb_listing_${_mid}`) || '{}')
              localStorage.setItem(`rb_listing_${_mid}`, JSON.stringify({ ...prev, lastRun: newLastRun }))
            } catch {}
          }
          setActivePanel('optimize')
        } else if (event.type === 'error') {
          es.close(); setOptimizing(false); setErrorMsg(event.message || 'Failed.'); setPhase('error')
        }
      }
      es.onerror = () => { es.close(); setOptimizing(false); setErrorMsg('Lost connection.'); setPhase('error') }
    } catch (err) { setOptimizing(false); setErrorMsg(err.message); setPhase('error') }
  }

  async function handleExport() {
    if (!jobId) return
    const token = localStorage.getItem('auth_token')
    const res = await fetch(`${API}/api/optimize/${jobId}/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!res.ok) return
    const blob = await res.blob()
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href = url; a.download = `listing_${jobId.slice(0,8)}_optimized.csv`; a.click()
    URL.revokeObjectURL(url)
  }

  function handleReset() {
    esRef.current?.close()
    setPhase('input'); setOriginal(null); setCurrent(null); setScoreData(null)
    setErrorMsg(''); setActiveUrl(''); setJobId(null); setOptimizing(false); setLastRun(null)
    listingRef.current = null
  }

  // ── Restore history item from cache (no re-run) or fall back to fresh analysis ──
  function handleHistoryLoad(h) {
    try {
      const raw = localStorage.getItem(`rb_listing_${h.itemId}`)
      if (raw) {
        const data = JSON.parse(raw)
        if (data.current && data.scoreData) {
          esRef.current?.close()
          setPhase('table')
          setActiveUrl(h.url)
          setOriginal(data.original || data.current)
          setCurrent(data.current)
          setScoreData(data.scoreData)
          setAuditTrail(data.auditTrail || null)
          setLastRun(data.lastRun || null)
          setJobId(null)          // no server-side job — optimize/chat require re-run
          setActivePanel(data.lastRun ? 'optimize' : null)
          setOptimizing(false)
          setErrorMsg('')
          return
        }
      }
    } catch {}
    // No cache → run fresh analysis
    handleSubmit(h.url)
  }

  if (authLoading) return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f5f5f5' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <div style={{ width: 18, height: 18, borderRadius: '50%', border: '2px solid #e4e4e7', borderTopColor: '#111', animation: 'spin 0.75s linear infinite' }}/>
        <span style={{ color: '#6b7280', fontSize: 14, fontWeight: 500 }}>Loading…</span>
      </div>
    </div>
  )

  if (!authUser) return <AuthPage onAuth={handleAuth}/>

  const hasAnalysis = phase === 'table' || phase === 'error'
  const itemId = activeUrl.match(/\/(?:itm|p)\/(?:[^/?#]+\/)?(\d{6,})/)?.[1]

  return (
    <div style={{ minHeight: '100vh', display: 'flex', background: '#F8FAFC', color: '#111827' }}>

      {/* ══════════ SIDEBAR ══════════════════════════════════════════════ */}
      <aside style={{
        position: 'fixed', left: 0, top: 0, height: '100vh', width: SIDEBAR_W,
        background: '#081120',
        borderRight: '1px solid #1E293B',
        display: 'flex', flexDirection: 'column', zIndex: 30,
        boxShadow: '4px 0 24px rgba(0,0,0,0.35)',
        overflow: 'hidden',
      }}>

        {/* Brand */}
        <div style={{ padding: '20px 18px 18px', borderBottom: '1px solid rgba(255,255,255,0.07)' }}>
          <SidebarBrand/>
        </div>

        {/* Nav */}
        <nav style={{ flex: 1, minHeight: 0, padding: '10px 10px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 1 }}>
          <NavItem icon={<IC.Plus/>} label="New Analysis" active={phase === 'input'} onClick={handleReset}/>

          {history.length > 0 && (
            <>
              <div style={{ height: 1, background: 'rgba(255,255,255,0.07)', margin: '12px 4px 8px' }}/>
              <p style={{
                fontSize: 11, fontWeight: 700, color: '#334155',
                textTransform: 'uppercase', letterSpacing: '0.1em',
                padding: '0 10px 6px',
              }}>Recent</p>
              {history.map(h => (
                <HistoryItem
                  key={h.itemId}
                  entry={h}
                  active={h.itemId === itemId}
                  onClick={() => handleHistoryLoad(h)}
                />
              ))}
            </>
          )}

          <div style={{ flex: 1 }}/>
          <NavItem icon={<IC.Download/>} label="Export CSV" onClick={handleExport} muted/>
        </nav>

        {/* Bottom */}
        <div style={{ borderTop: '1px solid rgba(255,255,255,0.07)' }}>
          <UsageMeter uses={authUser.uses_today} limit={authUser.daily_limit} isAdmin={authUser.is_admin}/>
          <div style={{ padding: '0 10px 14px' }}>
            <NavItem
              icon={<IC.LogOut/>}
              label={`Sign out — ${authUser.email.split('@')[0]}`}
              onClick={handleLogout}
              danger
            />
          </div>
        </div>
      </aside>

      {/* ══════════ MAIN CONTENT ═════════════════════════════════════════ */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: '100vh', marginLeft: SIDEBAR_W }}>

        {/* Top bar */}
        <header style={{
          position: 'sticky', top: 0, zIndex: 20,
          height: 52, display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '0 24px',
          background: '#ffffff',
          borderBottom: '1px solid #e4e4e7',
        }}>
          {/* Breadcrumb */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
            <span style={{ color: '#9ca3af', fontWeight: 500 }}>eBay Motors</span>
            <span style={{ color: '#d1d5db' }}>/</span>
            <span style={{ color: '#111', fontWeight: 600 }}>
              {phase === 'input' ? 'New Analysis' : phase === 'fetching' ? 'Analyzing…' : phase === 'table' ? 'Results' : 'Error'}
            </span>
            {itemId && phase !== 'input' && (
              <>
                <span style={{ color: '#d1d5db' }}>/</span>
                <code style={{
                  fontSize: 11, color: '#374151',
                  fontFamily: 'JetBrains Mono, monospace',
                  background: '#f5f5f5', padding: '2px 8px', borderRadius: 5,
                  border: '1px solid #e4e4e7',
                }}>
                  {itemId}
                </code>
              </>
            )}
          </div>

          {/* Right */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            {scoreData && <ScoreBadge scoreData={scoreData}/>}
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, paddingLeft: 12, borderLeft: '1px solid #e4e4e7' }}>
              <div style={{
                width: 28, height: 28, borderRadius: '50%',
                background: '#f5f5f5', border: '1px solid #e4e4e7',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: 11.5, fontWeight: 700, color: '#374151',
              }}>
                {(authUser.email[0] || 'U').toUpperCase()}
              </div>
              <span style={{ fontSize: 13, color: '#374151' }}>{authUser.email}</span>
              {authUser.is_admin && (
                <span style={{
                  fontSize: 9, fontWeight: 700, padding: '2px 7px', borderRadius: 4,
                  background: '#111', color: '#fff',
                  letterSpacing: '0.06em',
                }}>
                  ADMIN
                </span>
              )}
            </div>
          </div>
        </header>

        {/* Page content */}
        <main style={{ flex: 1, padding: '28px', maxWidth: 1180, width: '100%', margin: '0 auto' }}>

          {phase === 'input' && <UrlInput onSubmit={handleSubmit} authUser={authUser}/>}

          {phase === 'fetching' && (
            <div style={{
              position: 'fixed', top: 0, right: 0, bottom: 0, left: SIDEBAR_W,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              background: '#F8FAFC', zIndex: 100,
            }}>
              <ProgressFeed url={activeUrl}/>
            </div>
          )}

          {phase === 'error' && (
            <div style={{ maxWidth: 460, margin: '80px auto' }}>
              <div style={{
            background: '#fff', borderRadius: 12,
            border: '1px solid #e4e4e7',
            padding: 36, textAlign: 'center',
          }}>
                <div style={{
                  width: 48, height: 48, borderRadius: '50%',
                  background: '#FEF2F2', border: '1px solid #FECACA',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  margin: '0 auto 20px', color: '#DC2626',
                }}>
                  <IC.AlertCircle/>
                </div>
                <p style={{ fontSize: 17, fontWeight: 700, color: '#0F172A', marginBottom: 8 }}>
                  Analysis Failed
                </p>
                <p style={{ fontSize: 13, color: '#64748B', marginBottom: 28, lineHeight: 1.65 }}>
                  {errorMsg}
                </p>
                <button onClick={handleReset} className="btn-primary" style={{ padding: '10px 28px' }}>
                  Try Again
                </button>
              </div>
            </div>
          )}

          {phase === 'table' && original && current && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

              {/* 1. eBay-style listing card */}
              <ListingCard
                current={current}
                original={original}
                activeUrl={activeUrl}
                lastRun={lastRun}
              />

              {/* 2. Score gauge + dimension breakdown */}
              {scoreData && (
                <ScoreSummary
                  scoreData={scoreData}
                  auditTrail={auditTrail}
                  lastRun={lastRun}
                />
              )}

              {/* 3. Action buttons */}
              {scoreData && (
                <OptimizeEngine
                  scoreData={scoreData}
                  optimizing={optimizing}
                  lastRun={lastRun}
                  activePanel={activePanel}
                  onOptimize={handleOptimize}
                  onExport={handleExport}
                  jobId={jobId}
                  isAdmin={!!authUser?.is_admin}
                />
              )}

              {/* 4. Optimized listing — only when optimize tab active */}
              {activePanel === 'optimize' && lastRun && (
                <div className="animate-fadeIn">
                  <OptimizedCard
                    current={current}
                    original={original}
                    lastRun={lastRun}
                  />
                </div>
              )}

              {/* 5. Chat panel — only when chat tab active */}
              {activePanel === 'chat' && (
                <div className="animate-fadeIn">
                  <ChatBot
                    jobId={jobId}
                    current={current}
                    scoreData={scoreData}
                    auditTrail={auditTrail}
                  />
                </div>
              )}

              {/* 6. Admin debug panel — only when admin tab active */}
              {activePanel === 'admin' && authUser?.is_admin && (
                <div className="animate-fadeIn">
                  <AdminPipelinePanel
                    jobId={jobId}
                    token={localStorage.getItem('auth_token')}
                  />
                </div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
