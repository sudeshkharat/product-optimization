import { useState, useEffect } from 'react'

/* ── Icons ─────────────────────────────────────────────────────── */
const IC = {
  TrendingUp: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>
    </svg>
  ),
  List: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/>
      <line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>
    </svg>
  ),
  FileText: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
      <polyline points="14 2 14 8 20 8"/>
      <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
    </svg>
  ),
  BarChart: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
    </svg>
  ),
  Target: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>
    </svg>
  ),
  Zap: () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
    </svg>
  ),
  ArrowRight: () => (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>
    </svg>
  ),
  Check: () => (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12"/>
    </svg>
  ),
  ChevronRight: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="9 18 15 12 9 6"/>
    </svg>
  ),
}

/* ── Shared components ─────────────────────────────────────────── */
function LogoBrand({ dark = false }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
      <div style={{
        width: 34, height: 34, borderRadius: 4, flexShrink: 0,
        background: '#2874f0',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        boxShadow: '0 2px 6px rgba(40,116,240,0.4)',
      }}>
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
          <polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/>
          <polyline points="17 6 23 6 23 12"/>
        </svg>
      </div>
      <span style={{ fontSize: 17, fontWeight: 800, letterSpacing: '-0.02em', color: dark ? '#f1f5f9' : '#212121' }}>
        Rev<span style={{ color: '#2874f0' }}>Boost</span>
      </span>
    </div>
  )
}

/* ── Navbar ────────────────────────────────────────────────────── */
function Navbar({ onGetStarted }) {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const fn = () => setScrolled(window.scrollY > 20)
    window.addEventListener('scroll', fn)
    return () => window.removeEventListener('scroll', fn)
  }, [])

  return (
    <nav style={{
      position: 'fixed', top: 0, left: 0, right: 0, zIndex: 100, height: 60,
      background: scrolled ? 'rgba(255,255,255,0.92)' : 'rgba(255,255,255,0.98)',
      backdropFilter: 'blur(16px)',
      borderBottom: scrolled ? '1px solid rgba(15,23,42,0.07)' : '1px solid transparent',
      transition: 'border-color 0.2s, background 0.2s',
      display: 'flex', alignItems: 'center',
    }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', width: '100%', padding: '0 32px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <LogoBrand/>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button onClick={onGetStarted} style={{ padding: '7px 18px', borderRadius: 4, fontSize: 14, fontWeight: 500, color: '#2874f0', background: 'transparent', border: '1px solid #2874f0', cursor: 'pointer', transition: 'all 0.15s' }}
            onMouseEnter={e => { e.currentTarget.style.background = '#e8f0fe' }}
            onMouseLeave={e => { e.currentTarget.style.background = 'transparent' }}>
            Sign in
          </button>
          <button onClick={onGetStarted} style={{ padding: '7px 18px', borderRadius: 4, fontSize: 14, fontWeight: 700, color: '#fff', background: '#ff9f00', border: 'none', cursor: 'pointer', boxShadow: '0 1px 3px rgba(255,159,0,0.3)', transition: 'background 0.15s' }}
            onMouseEnter={e => e.currentTarget.style.background = '#f09000'}
            onMouseLeave={e => e.currentTarget.style.background = '#ff9f00'}>
            Get started free
          </button>
        </div>
      </div>
    </nav>
  )
}

/* ── Hero ──────────────────────────────────────────────────────── */
function Hero({ onGetStarted }) {
  const DIMS = [
    { label: 'Title SEO',    score: 16, max: 30, color: '#ff9f00' },
    { label: 'Item Specifics', score: 9,  max: 30, color: '#ff6161' },
    { label: 'Description',  score: 12, max: 20, color: '#ff9f00' },
    { label: 'Category',     score: 10, max: 20, color: '#26a541' },
  ]
  return (
    <section style={{ paddingTop: 140, paddingBottom: 96, background: 'linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%)', textAlign: 'center' }}>
      <div style={{ maxWidth: 780, margin: '0 auto', padding: '0 32px' }}>

        {/* Badge */}
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 7, padding: '5px 14px', borderRadius: 99, marginBottom: 28, background: '#e8f0fe', border: '1px solid #bbdefb' }}>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#2874f0', display: 'inline-block' }}/>
          <span style={{ fontSize: 12.5, fontWeight: 600, color: '#2874f0', letterSpacing: '0.01em' }}>AI-Powered · Built for eBay Motors Parts Sellers</span>
        </div>

        {/* Headline */}
        <h1 style={{ fontSize: 'clamp(36px, 5.5vw, 60px)', fontWeight: 900, lineHeight: 1.07, letterSpacing: '-0.045em', color: '#0F172A', margin: '0 0 20px' }}>
          Turn Weak Listings Into<br/>
          <span style={{ color: '#2874f0' }}>High-Performing Search Results</span>
        </h1>

        {/* Sub */}
        <p style={{ fontSize: 18, color: '#64748B', lineHeight: 1.7, margin: '0 auto 36px', maxWidth: 560 }}>
          AI that rewrites titles, enriches item specifics, and benchmarks competitors — in under 60 seconds.
        </p>

        {/* CTA */}
        <button onClick={onGetStarted} style={{
          padding: '14px 34px', borderRadius: 4, fontSize: 16, fontWeight: 700,
          color: '#fff', background: '#ff9f00', border: 'none', cursor: 'pointer',
          display: 'inline-flex', alignItems: 'center', gap: 8,
          boxShadow: '0 4px 16px rgba(255,159,0,0.4)',
          transition: 'background 0.15s, box-shadow 0.15s, transform 0.1s',
          letterSpacing: '0.01em', marginBottom: 22,
        }}
          onMouseEnter={e => { e.currentTarget.style.background = '#f09000'; e.currentTarget.style.transform = 'translateY(-1px)' }}
          onMouseLeave={e => { e.currentTarget.style.background = '#ff9f00'; e.currentTarget.style.transform = 'none' }}>
          Analyze Your First Listing Free <IC.ArrowRight/>
        </button>

        {/* Trust */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 22, flexWrap: 'wrap' }}>
          {['No credit card required', '3 free audits per day', 'eBay policy safe'].map(t => (
            <span key={t} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 13, color: '#94A3B8', fontWeight: 500 }}>
              <span style={{ color: '#16A34A' }}><IC.Check/></span>{t}
            </span>
          ))}
        </div>

        {/* Score preview mockup */}
        <div style={{ marginTop: 60, background: '#FFFFFF', border: '1px solid rgba(15,23,42,0.08)', borderRadius: 20, boxShadow: '0 8px 40px rgba(15,23,42,0.10), 0 2px 8px rgba(15,23,42,0.06)', padding: '24px', textAlign: 'left', maxWidth: 580, margin: '60px auto 0' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              {['#ff6161','#ff9f00','#22C55E'].map(c => <div key={c} style={{ width: 8, height: 8, borderRadius: '50%', background: c }}/>)}
              <span style={{ fontSize: 11.5, color: '#94A3B8', fontFamily: 'JetBrains Mono, monospace', marginLeft: 6 }}>ebay.com/itm/175823904561</span>
            </div>
            <span style={{ fontSize: 11, fontWeight: 700, padding: '2px 9px', borderRadius: 6, background: '#FEF3C7', color: '#D97706', border: '1px solid #FDE68A' }}>47/100</span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginBottom: 18 }}>
            {DIMS.map(d => (
              <div key={d.label} style={{ padding: '10px 12px', borderRadius: 10, background: '#F8FAFC', border: '1px solid rgba(15,23,42,0.05)' }}>
                <p style={{ fontSize: 11, color: '#94A3B8', marginBottom: 6, fontWeight: 500 }}>{d.label}</p>
                <p style={{ fontSize: 20, fontWeight: 800, color: d.color, fontFamily: 'JetBrains Mono, monospace', letterSpacing: '-0.03em', lineHeight: 1, margin: 0 }}>
                  {d.score}<span style={{ fontSize: 10, color: '#CBD5E1', fontWeight: 400 }}>/{d.max}</span>
                </p>
              </div>
            ))}
          </div>

          <div style={{ padding: '10px 14px', borderRadius: 9, background: '#e8f0fe', border: '1px solid #bbdefb', display: 'flex', alignItems: 'center', gap: 9 }}>
            <span style={{ fontSize: 14, flexShrink: 0 }}>✦</span>
            <span style={{ fontSize: 13, color: '#1a65e8', fontWeight: 500 }}>
              <strong>4 critical improvements found</strong> — title keywords, 9 missing item specifics, MPN validation
            </span>
          </div>
        </div>

      </div>
    </section>
  )
}

/* ── Before / After ────────────────────────────────────────────── */
function BeforeAfter() {
  const AFTER_WORDS = [
    { text: 'OEM',           highlight: true },
    { text: 'Front',         highlight: true },
    { text: 'Brake Pad Set', highlight: true },
    { text: 'for',           highlight: false },
    { text: '2012–2017',     highlight: true },
    { text: 'Toyota Camry',  highlight: true },
    { text: '|',             highlight: false },
    { text: 'Ceramic',       highlight: true },
    { text: 'Premium',       highlight: true },
  ]
  return (
    <section style={{ background: '#0F172A', padding: '88px 0' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px' }}>

        <div style={{ textAlign: 'center', marginBottom: 52 }}>
          <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: '#2874f0', display: 'block', marginBottom: 12 }}>Title Optimization</span>
          <h2 style={{ fontSize: 'clamp(26px, 3.5vw, 40px)', fontWeight: 800, color: '#FFFFFF', letterSpacing: '-0.03em', margin: '0 0 12px' }}>Watch your title transform</h2>
          <p style={{ fontSize: 15, color: 'rgba(255,255,255,0.45)', lineHeight: 1.65, margin: 0 }}>AI rewrites with high-traffic keywords, proper structure, and fitment signals.</p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 52px 1fr', gap: 0, alignItems: 'center' }}>

          {/* Before */}
          <div style={{ padding: '26px 24px 22px', background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'rgba(255,255,255,0.28)' }}>Before</span>
              <span style={{ fontSize: 11, padding: '2px 8px', borderRadius: 6, background: 'rgba(239,68,68,0.15)', color: '#F87171', border: '1px solid rgba(239,68,68,0.25)', fontWeight: 600 }}>47/100</span>
            </div>
            <p style={{ fontSize: 16, color: 'rgba(255,255,255,0.42)', lineHeight: 1.65, margin: '0 0 16px', fontFamily: 'inherit' }}>
              2012 Toyota Camry brake pad front set OEM
            </p>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {['39 chars', 'no keywords', 'no year range'].map(t => (
                <span key={t} style={{ fontSize: 11, padding: '2px 8px', borderRadius: 6, background: 'rgba(239,68,68,0.10)', color: '#F87171', border: '1px solid rgba(239,68,68,0.18)', fontWeight: 500 }}>✗ {t}</span>
              ))}
            </div>
          </div>

          {/* Arrow */}
          <div style={{ display: 'flex', justifyContent: 'center' }}>
            <div style={{ width: 36, height: 36, borderRadius: '50%', background: '#2874f0', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', flexShrink: 0 }}>
              <IC.ChevronRight/>
            </div>
          </div>

          {/* After */}
          <div style={{ padding: '26px 24px 22px', background: 'rgba(37,99,235,0.09)', border: '1px solid rgba(37,99,235,0.28)', borderRadius: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
              <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'rgba(255,255,255,0.28)' }}>After</span>
              <span style={{ fontSize: 11, padding: '2px 8px', borderRadius: 6, background: 'rgba(16,185,129,0.15)', color: '#34D399', border: '1px solid rgba(16,185,129,0.25)', fontWeight: 600 }}>91/100</span>
            </div>
            <p style={{ fontSize: 16, color: 'rgba(255,255,255,0.85)', lineHeight: 1.65, margin: '0 0 16px', display: 'flex', flexWrap: 'wrap', gap: '3px 5px', alignItems: 'center' }}>
              {AFTER_WORDS.map((w, i) =>
                w.highlight
                  ? <span key={i} style={{ background: 'rgba(37,99,235,0.25)', color: '#93C5FD', borderRadius: 5, padding: '1px 6px', border: '1px solid rgba(37,99,235,0.38)', fontWeight: 500 }}>{w.text}</span>
                  : <span key={i} style={{ color: 'rgba(255,255,255,0.45)' }}>{w.text}</span>
              )}
            </p>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {['72 chars', '+5 keywords', 'year range added'].map(t => (
                <span key={t} style={{ fontSize: 11, padding: '2px 8px', borderRadius: 6, background: 'rgba(16,185,129,0.10)', color: '#34D399', border: '1px solid rgba(16,185,129,0.18)', fontWeight: 500 }}>✓ {t}</span>
              ))}
            </div>
          </div>

        </div>
      </div>
    </section>
  )
}

/* ── Features ──────────────────────────────────────────────────── */
const FEATURES = [
  { icon: <IC.TrendingUp/>, color: '#2874f0', bg: '#e8f0fe', title: 'Title Optimization',       desc: 'Rewrites your title with high-traffic eBay Motors keywords, proper structure, and optimal character count.', detail: 'Before/after comparison with keyword highlights' },
  { icon: <IC.List/>,       color: '#7C3AED', bg: '#F5F3FF', title: 'Item Specifics Enrichment', desc: 'Detects missing metadata and auto-fills Brand, MPN, Placement, Material, and more — with confidence scores.', detail: 'Avg. 8–12 specs filled per listing' },
  { icon: <IC.FileText/>,   color: '#0891B2', bg: '#ECFEFF', title: 'Description Rewrite',       desc: 'Transforms thin, keyword-poor descriptions into structured, SEO-rich copy that converts browsers into buyers.', detail: 'Readability, keywords, formatting' },
  { icon: <IC.BarChart/>,   color: '#D97706', bg: '#FFFBEB', title: 'Competitor Intelligence',   desc: 'Compares your listing against top-ranking sellers to surface pricing gaps, missing keywords, and content weaknesses.', detail: 'Real eBay search results via live API' },
  { icon: <IC.Target/>,     color: '#16A34A', bg: '#F0FDF4', title: 'Listing Health Score',      desc: 'Instant 0–100 audit across Title, Specs, Description, and Category — with prioritized fix recommendations.', detail: 'Multi-dimension score with issue breakdown' },
  { icon: <IC.Zap/>,        color: '#DC2626', bg: '#FEF2F2', title: 'AI Recommendations',        desc: 'Ranked list of highest-impact improvements sorted by visibility gain — so you fix what matters most first.', detail: 'Powered by SambaNova + Gemini fallback chain' },
]

function Features() {
  return (
    <section style={{ background: '#F8FAFC', padding: '96px 0' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px' }}>
        <div style={{ textAlign: 'center', marginBottom: 56 }}>
          <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.10em', textTransform: 'uppercase', color: '#2874f0', display: 'block', marginBottom: 12 }}>What RevBoost AI Does</span>
          <h2 style={{ fontSize: 'clamp(26px, 3.5vw, 40px)', fontWeight: 800, color: '#0F172A', letterSpacing: '-0.03em', margin: '0 0 14px' }}>Every angle of your listing, analyzed</h2>
          <p style={{ fontSize: 16, color: '#64748B', lineHeight: 1.65, maxWidth: 480, margin: '0 auto' }}>Six intelligence modules that work together to maximize your eBay Motors visibility.</p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
          {FEATURES.map(f => (
            <div key={f.title} style={{ background: '#FFFFFF', border: '1px solid rgba(15,23,42,0.07)', borderRadius: 16, padding: '24px 22px', transition: 'box-shadow 0.15s, transform 0.15s' }}
              onMouseEnter={e => { e.currentTarget.style.boxShadow = '0 8px 32px rgba(15,23,42,0.10)'; e.currentTarget.style.transform = 'translateY(-2px)' }}
              onMouseLeave={e => { e.currentTarget.style.boxShadow = 'none'; e.currentTarget.style.transform = 'none' }}>
              <div style={{ width: 40, height: 40, borderRadius: 11, background: f.bg, color: f.color, display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: 16 }}>
                {f.icon}
              </div>
              <h3 style={{ fontSize: 15, fontWeight: 700, color: '#0F172A', margin: '0 0 8px', letterSpacing: '-0.01em' }}>{f.title}</h3>
              <p style={{ fontSize: 13.5, color: '#64748B', lineHeight: 1.65, margin: '0 0 14px' }}>{f.desc}</p>
              <p style={{ fontSize: 12, color: f.color, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, margin: 0 }}>
                <IC.ChevronRight/>{f.detail}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

/* ── Competitor Table ──────────────────────────────────────────── */
const COMP_ROWS = [
  { metric: 'Title Quality',     youLabel: '62',     topLabel: '91',        youColor: '#D97706', topColor: '#16A34A', youBg: '#FFFBEB', topBg: '#F0FDF4', youBorder: '#FDE68A', topBorder: '#BBF7D0' },
  { metric: 'Specs Count',       youLabel: '11',     topLabel: '24',        youColor: '#DC2626', topColor: '#16A34A', youBg: '#FEF2F2', topBg: '#F0FDF4', youBorder: '#FECACA', topBorder: '#BBF7D0' },
  { metric: 'Keyword Density',   youLabel: 'Low',    topLabel: 'High',      youColor: '#D97706', topColor: '#16A34A', youBg: '#FFFBEB', topBg: '#F0FDF4', youBorder: '#FDE68A', topBorder: '#BBF7D0' },
  { metric: 'Description Score', youLabel: 'Medium', topLabel: 'Excellent', youColor: '#D97706', topColor: '#16A34A', youBg: '#FFFBEB', topBg: '#F0FDF4', youBorder: '#FDE68A', topBorder: '#BBF7D0' },
]

function CompetitorTable() {
  return (
    <section style={{ background: '#FFFFFF', padding: '96px 0' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 72, alignItems: 'center' }}>

          <div>
            <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.10em', textTransform: 'uppercase', color: '#2874f0', display: 'block', marginBottom: 14 }}>Competitor Intelligence</span>
            <h2 style={{ fontSize: 'clamp(24px, 3vw, 38px)', fontWeight: 800, color: '#0F172A', letterSpacing: '-0.03em', lineHeight: 1.15, margin: '0 0 18px' }}>
              See exactly why competitors rank higher
            </h2>
            <p style={{ fontSize: 15, color: '#64748B', lineHeight: 1.7, margin: '0 0 28px' }}>
              RevBoost AI pulls real competitor listings and breaks down the gap — title quality, spec count, keyword density, and description score. You see the exact delta, not a vague estimate.
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {['Live eBay search results via SerpApi', 'Average price intelligence', 'Keyword gap analysis', 'Content quality comparison'].map(t => (
                <div key={t} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 14, color: '#334155' }}>
                  <span style={{ color: '#16A34A', flexShrink: 0 }}><IC.Check/></span>{t}
                </div>
              ))}
            </div>
          </div>

          <div style={{ background: '#FFFFFF', border: '1px solid rgba(15,23,42,0.08)', borderRadius: 20, overflow: 'hidden', boxShadow: '0 4px 24px rgba(15,23,42,0.07)' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', padding: '12px 20px', background: '#F8FAFC', borderBottom: '1px solid rgba(15,23,42,0.06)' }}>
              <span style={{ fontSize: 11, fontWeight: 700, color: '#94A3B8', letterSpacing: '0.07em', textTransform: 'uppercase' }}>Metric</span>
              <span style={{ fontSize: 11, fontWeight: 700, color: '#D97706', letterSpacing: '0.07em', textTransform: 'uppercase', textAlign: 'center' }}>You</span>
              <span style={{ fontSize: 11, fontWeight: 700, color: '#16A34A', letterSpacing: '0.07em', textTransform: 'uppercase', textAlign: 'center' }}>Top Sellers</span>
            </div>
            {COMP_ROWS.map((row, i) => (
              <div key={row.metric} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', padding: '14px 20px', borderBottom: i < COMP_ROWS.length - 1 ? '1px solid rgba(15,23,42,0.05)' : 'none' }}>
                <span style={{ fontSize: 13, color: '#334155', fontWeight: 500 }}>{row.metric}</span>
                <div style={{ textAlign: 'center' }}>
                  <span style={{ fontSize: 12.5, fontWeight: 700, color: row.youColor, background: row.youBg, border: `1px solid ${row.youBorder}`, borderRadius: 6, padding: '2px 10px', fontFamily: 'JetBrains Mono, monospace' }}>{row.youLabel}</span>
                </div>
                <div style={{ textAlign: 'center' }}>
                  <span style={{ fontSize: 12.5, fontWeight: 700, color: row.topColor, background: row.topBg, border: `1px solid ${row.topBorder}`, borderRadius: 6, padding: '2px 10px', fontFamily: 'JetBrains Mono, monospace' }}>{row.topLabel}</span>
                </div>
              </div>
            ))}
            <div style={{ padding: '12px 20px', background: '#F8FAFC', borderTop: '1px solid rgba(15,23,42,0.06)' }}>
              <p style={{ fontSize: 12.5, color: '#64748B', margin: 0 }}>Based on <strong style={{ color: '#0F172A' }}>live eBay search results</strong> for your listing keywords</p>
            </div>
          </div>

        </div>
      </div>
    </section>
  )
}

/* ── Score Showcase ────────────────────────────────────────────── */
const SCORE_DIMS = [
  { label: 'Title SEO',       score: 26, max: 30 },
  { label: 'Item Specifics',  score: 24, max: 30 },
  { label: 'Description',     score: 17, max: 20 },
  { label: 'Category',        score: 16, max: 20 },
]

function ScoreShowcase() {
  const total = 83
  return (
    <section style={{ background: '#F8FAFC', padding: '96px 0' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 72, alignItems: 'center' }}>

          <div style={{ background: '#FFFFFF', border: '1px solid rgba(15,23,42,0.08)', borderRadius: 20, padding: '32px', boxShadow: '0 4px 24px rgba(15,23,42,0.07)' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 24 }}>
              <div>
                <p style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#94A3B8', marginBottom: 6 }}>Listing Health Score</p>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 6 }}>
                  <span style={{ fontSize: 56, fontWeight: 900, color: '#26a541', letterSpacing: '-0.05em', fontFamily: 'JetBrains Mono, monospace', lineHeight: 1 }}>{total}</span>
                  <span style={{ fontSize: 24, color: '#CBD5E1', fontFamily: 'JetBrains Mono, monospace', fontWeight: 400 }}>/100</span>
                </div>
              </div>
              <span style={{ padding: '5px 13px', borderRadius: 99, background: '#F0FDF4', border: '1px solid #BBF7D0', fontSize: 13, fontWeight: 700, color: '#16A34A' }}>↑ +36 pts</span>
            </div>
            <div style={{ height: 7, borderRadius: 99, background: '#F1F5F9', marginBottom: 24, overflow: 'hidden' }}>
              <div style={{ height: 7, borderRadius: 99, background: 'linear-gradient(90deg, #2874f0 0%, #26a541 100%)', width: `${total}%` }}/>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {SCORE_DIMS.map(d => (
                <div key={d.label}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 6 }}>
                    <span style={{ fontSize: 13, color: '#334155', fontWeight: 500 }}>{d.label}</span>
                    <span style={{ fontSize: 12.5, fontWeight: 700, color: '#26a541', fontFamily: 'JetBrains Mono, monospace' }}>{d.score}/{d.max}</span>
                  </div>
                  <div style={{ height: 5, borderRadius: 99, background: '#F1F5F9' }}>
                    <div style={{ height: 5, borderRadius: 99, background: '#26a541', width: `${(d.score / d.max) * 100}%` }}/>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.10em', textTransform: 'uppercase', color: '#2874f0', display: 'block', marginBottom: 14 }}>Listing Health Score</span>
            <h2 style={{ fontSize: 'clamp(24px, 3vw, 38px)', fontWeight: 800, color: '#0F172A', letterSpacing: '-0.03em', lineHeight: 1.15, margin: '0 0 18px' }}>
              Know your exact score across every dimension
            </h2>
            <p style={{ fontSize: 15, color: '#64748B', lineHeight: 1.7, margin: '0 0 28px' }}>
              Our 100-point audit scores your listing across Title SEO, Item Specifics, Description quality, and Category accuracy — with specific, actionable issues for each dimension.
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {[
                { pts: '/30', label: 'Title quality — keyword density, length, structure' },
                { pts: '/30', label: 'Item specifics — completeness and accuracy' },
                { pts: '/20', label: 'Description — readability, SEO, conversion copy' },
                { pts: '/20', label: 'Category — correct taxonomy and fitment alignment' },
              ].map(d => (
                <div key={d.label} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <span style={{ fontSize: 12, fontWeight: 700, color: '#2874f0', fontFamily: 'JetBrains Mono, monospace', background: '#e8f0fe', border: '1px solid #bbdefb', borderRadius: 7, padding: '3px 9px', flexShrink: 0 }}>{d.pts}</span>
                  <span style={{ fontSize: 13.5, color: '#334155' }}>{d.label}</span>
                </div>
              ))}
            </div>
          </div>

        </div>
      </div>
    </section>
  )
}

/* ── Stats bar ─────────────────────────────────────────────────── */
const STATS = [
  { val: '< 60s', label: 'Average optimization time',    color: '#2874f0' },
  { val: '100pt', label: 'Maximum listing health score', color: '#26a541' },
  { val: '6+',    label: 'AI models in fallback chain',  color: '#7C3AED' },
  { val: 'Free',  label: '3 audits/day, no card needed', color: '#ff9f00' },
]

function Stats() {
  return (
    <section style={{ background: '#0F172A', padding: '56px 0' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)' }}>
          {STATS.map((s, i) => (
            <div key={s.label} style={{ padding: '20px 28px', textAlign: 'center', borderRight: i < STATS.length - 1 ? '1px solid rgba(255,255,255,0.06)' : 'none' }}>
              <p style={{ fontSize: 38, fontWeight: 900, letterSpacing: '-0.04em', fontFamily: 'JetBrains Mono, monospace', color: s.color, lineHeight: 1, marginBottom: 8 }}>{s.val}</p>
              <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.40)', lineHeight: 1.4, margin: 0 }}>{s.label}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

/* ── Final CTA ─────────────────────────────────────────────────── */
function FinalCTA({ onGetStarted }) {
  return (
    <section style={{ background: '#2874f0', padding: '96px 0', textAlign: 'center' }}>
      <div style={{ maxWidth: 600, margin: '0 auto', padding: '0 32px' }}>
        <h2 style={{ fontSize: 'clamp(28px, 4vw, 46px)', fontWeight: 900, color: '#FFFFFF', letterSpacing: '-0.04em', margin: '0 0 16px', lineHeight: 1.1 }}>
          Start optimizing your first listing — free
        </h2>
        <p style={{ fontSize: 16, color: 'rgba(255,255,255,0.70)', lineHeight: 1.7, margin: '0 0 36px' }}>
          Paste any eBay Motors URL and get an instant AI audit with title rewrite, spec enrichment, and competitor analysis — in under 60 seconds.
        </p>
        <button onClick={onGetStarted} style={{ padding: '15px 36px', borderRadius: 12, fontSize: 16, fontWeight: 700, color: '#2874f0', background: '#FFFFFF', border: 'none', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 8, boxShadow: '0 4px 20px rgba(0,0,0,0.18)', transition: 'transform 0.1s, box-shadow 0.15s', letterSpacing: '-0.01em' }}
          onMouseEnter={e => { e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 8px 32px rgba(0,0,0,0.24)' }}
          onMouseLeave={e => { e.currentTarget.style.transform = 'none'; e.currentTarget.style.boxShadow = '0 4px 20px rgba(0,0,0,0.18)' }}>
          Get Started Free <IC.ArrowRight/>
        </button>
        <div style={{ display: 'flex', justifyContent: 'center', gap: 22, marginTop: 24, flexWrap: 'wrap' }}>
          {['No credit card', '3 free audits/day', 'eBay policy safe'].map(t => (
            <span key={t} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 13, color: 'rgba(255,255,255,0.60)', fontWeight: 500 }}>
              <span style={{ color: 'rgba(255,255,255,0.80)' }}><IC.Check/></span>{t}
            </span>
          ))}
        </div>
      </div>
    </section>
  )
}

/* ── Footer ────────────────────────────────────────────────────── */
function Footer() {
  return (
    <footer style={{ background: '#0C1220', padding: '36px 0', borderTop: '1px solid rgba(255,255,255,0.05)' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '0 32px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
        <LogoBrand dark/>
        <p style={{ fontSize: 13, color: 'rgba(255,255,255,0.28)', margin: 0 }}>
          © 2025 RevBoost AI · AI-Powered eBay Motors Listing Intelligence
        </p>
      </div>
    </footer>
  )
}

/* ── Main ──────────────────────────────────────────────────────── */
export default function LandingPage({ onGetStarted }) {
  return (
    <div style={{ background: '#FFFFFF', fontFamily: "'Inter', system-ui, sans-serif" }}>
      <Navbar onGetStarted={onGetStarted}/>
      <Hero onGetStarted={onGetStarted}/>
      <BeforeAfter/>
      <Features/>
      <CompetitorTable/>
      <ScoreShowcase/>
      <Stats/>
      <FinalCTA onGetStarted={onGetStarted}/>
      <Footer/>
    </div>
  )
}
