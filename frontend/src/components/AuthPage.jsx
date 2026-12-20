import { useState } from 'react'

const API = import.meta.env.VITE_API_URL || ''

/* ── Speedometer logo (self-contained) ── */
function SpeedoLogo({ size = 85, uid = 'auth' }) {
  const gB = `authBlue_${uid}`, gF = `authFace_${uid}`
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" fill="none"
      style={{ borderRadius: 16, boxShadow: '0 0 0 2px rgba(147,197,253,0.55), 0 0 28px 8px rgba(37,99,235,0.55), 0 8px 32px rgba(8,15,36,0.75)', display: 'block' }}>
      <defs>
        <linearGradient id={gB} x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#1d4ed8"/><stop offset="100%" stopColor="#60a5fa"/>
        </linearGradient>
        <radialGradient id={gF} cx="50%" cy="44%" r="58%">
          <stop offset="0%" stopColor="#1e293b"/><stop offset="100%" stopColor="#080f24"/>
        </radialGradient>
      </defs>
      <rect width="100" height="100" rx="18" fill="#080f24"/>
      <rect width="100" height="100" rx="18" fill="none" stroke="rgba(147,197,253,0.15)" strokeWidth="1.5"/>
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

const EyeIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
    <circle cx="12" cy="12" r="3"/>
  </svg>
)
const EyeOffIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/>
    <line x1="1" y1="1" x2="23" y2="23"/>
  </svg>
)

export default function AuthPage({ onAuth }) {
  const [tab,      setTab]      = useState('login')
  const [name,     setName]     = useState('')
  const [email,    setEmail]    = useState('')
  const [password, setPassword] = useState('')
  const [loading,  setLoading]  = useState(false)
  const [error,    setError]    = useState('')
  const [showPass, setShowPass] = useState(false)

  function switchTab(t) {
    setTab(t); setError(''); setName(''); setEmail(''); setPassword('')
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const endpoint = tab === 'signup' ? '/auth/signup' : '/auth/login'
      const body = tab === 'signup'
        ? { email: email.trim(), password, name: name.trim() }
        : { email: email.trim(), password }
      const res = await fetch(`${API}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      let data = {}
      try { data = await res.json() } catch {}
      if (!res.ok) throw new Error(data.detail || `Server error (${res.status})`)
      localStorage.setItem('auth_token', data.token)
      onAuth({ email: data.email, is_admin: data.is_admin, uses_today: data.uses_today, daily_limit: data.daily_limit })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <style>{`
        @keyframes spin        { to { transform: rotate(360deg); } }
        @keyframes fadeUp      { from { opacity:0; transform:translateY(22px); } to { opacity:1; transform:translateY(0); } }
        @keyframes borderGlow  { 0%,100% { opacity:.6; } 50% { opacity:1; } }
        @keyframes shimmer     { 0% { background-position: -400px 0; } 100% { background-position: 400px 0; } }
        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
        html, body, #root { height: 100%; }

        /* dot-grid pattern on LHS */
        .dot-grid {
          position: absolute; inset: 0; pointer-events: none;
          background-image: radial-gradient(rgba(96,180,255,0.18) 1px, transparent 1px);
          background-size: 28px 28px;
        }

        /* static border on card — no shimmer */
        .gray-shimmer {
          border: 1.5px solid rgba(0,0,0,0.07) !important;
        }

        /* shimmer text on Optimization */
        .shimmer-text {
          background: linear-gradient(90deg, #60B4FF 0%, #a8d8ff 40%, #60B4FF 60%, #38aaff 100%);
          background-size: 400px 100%;
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          animation: shimmer 3s linear infinite;
        }
      `}</style>

      <div style={{
        position: 'fixed', inset: 0,
        display: 'grid',
        gridTemplateColumns: '1fr 1.6fr',
        fontFamily: "'Segoe UI', system-ui, sans-serif",
      }}>

        {/* ── Blurred background image — full page ── */}
        <div style={{
          position: 'absolute', inset: '-30px',
          backgroundImage: "url('/brake-hero.png')",
          backgroundSize: 'cover',
          backgroundPosition: 'center',
          filter: 'blur(7px)',
          transform: 'scale(1.08)',
          zIndex: 0,
        }}/>

        {/* ── Dark overlay — full page ── */}
        <div style={{
          position: 'absolute', inset: 0, zIndex: 1,
          background: 'linear-gradient(120deg, rgba(4,10,40,0.82) 0%, rgba(8,18,60,0.70) 100%)',
        }}/>

        {/* ── Dot-grid texture (LHS only) ── */}
        <div className="dot-grid" style={{ zIndex: 1, right: '38%' }}/>

        {/* ── Radial glow behind card (RHS) ── */}
        <div style={{
          position: 'absolute', zIndex: 1,
          right: '-5%', top: '50%', transform: 'translateY(-50%)',
          width: 700, height: 700,
          borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(40,116,240,0.22) 0%, rgba(40,116,240,0.08) 45%, transparent 70%)',
          pointerEvents: 'none',
        }}/>

        {/* ════════════════════════════════
            LEFT — logo + centered tagline
        ════════════════════════════════ */}
        <div style={{
          position: 'relative', zIndex: 2,
          display: 'flex', flexDirection: 'column',
          justifyContent: 'space-between',
          padding: '36px 44px 48px 72px',
        }}>

          {/* Logo top-left — RevBoost Speedometer */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <SpeedoLogo size={88} uid="lp"/>
            <div>
              <div style={{ fontSize: 26, fontWeight: 900, color: '#fff', letterSpacing: '-0.03em', lineHeight: 1 }}>
                RevBoost<span style={{ color: '#60a5fa' }}>AI</span>
              </div>
              <div style={{ fontSize: 11, fontWeight: 700, color: 'rgba(255,255,255,0.45)', letterSpacing: '0.12em', textTransform: 'uppercase', marginTop: 4 }}>
                eBay Motors · Listing Intelligence
              </div>
            </div>
          </div>

          {/* Tagline — vertically centered in left half */}
          <div style={{ flex: 1, display: 'flex', alignItems: 'center' }}>
            <div>
              <div style={{
                display: 'inline-flex', alignItems: 'center', gap: 8,
                background: 'rgba(40,116,240,0.22)',
                border: '1px solid rgba(96,180,255,0.30)',
                borderRadius: 99, padding: '8px 20px', marginBottom: 28,
              }}>
                <span style={{ width: 10, height: 10, borderRadius: '50%', background: '#60B4FF', display: 'block' }}/>
                <span style={{ fontSize: 18, fontWeight: 700, color: '#93C5FD', letterSpacing: '0.04em' }}>
                  AI-Powered Platform
                </span>
              </div>
              <h1 style={{
                fontSize: 69, fontWeight: 900, color: '#fff',
                lineHeight: 1.08, letterSpacing: '-0.04em', marginBottom: 20,
                textShadow: '0 4px 24px rgba(0,0,0,0.35)',
              }}>
                Intelligent<br/>
                Listing<br/>
                <span className="shimmer-text">Optimization.</span>
              </h1>
              <p style={{
                fontSize: 24, color: 'rgba(255,255,255,0.58)',
                lineHeight: 1.70, whiteSpace: 'nowrap',
                textShadow: '0 2px 10px rgba(0,0,0,0.25)',
              }}>
                Title rewriting, spec enrichment, competitor analysis,<br/>and listing health scoring — all in under 60 seconds.
              </p>
            </div>
          </div>

          {/* Bottom trust row */}
          <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap' }}>
            {['3 free audits/day', 'No credit card', 'eBay safe'].map(t => (
              <div key={t} style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none"
                  stroke="#34D399" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
                <span style={{ fontSize: 20, color: 'rgba(255,255,255,0.55)', fontWeight: 500 }}>{t}</span>
              </div>
            ))}
          </div>
        </div>

        {/* ════════════════════════════════
            RIGHT — floating card
        ════════════════════════════════ */}
        <div style={{
          position: 'relative', zIndex: 2,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          padding: '32px 48px',
        }}>
          <div className="gray-shimmer" style={{
            width: '100%', maxWidth: 720,
            background: '#ffffff',
            borderRadius: 20,
            boxShadow: '0 32px 90px rgba(0,0,0,0.55)',
            padding: '60px 60px 48px',
            animation: 'fadeUp 0.40s ease-out both',
          }}>

            {/* Heading — 51 × 0.75 = 38 */}
            <h2 style={{
              fontSize: 38, fontWeight: 800, color: '#111827',
              letterSpacing: '-0.03em', marginBottom: 8, lineHeight: 1.15,
            }}>
              {tab === 'login' ? 'Welcome Back' : 'Create Account'}
            </h2>

            {/* Subtitle — 23 × 0.75 = 17, nowrap to stop wrapping */}
            <p style={{ fontSize: 17, color: '#6B7280', marginBottom: 28, lineHeight: 1.55, whiteSpace: 'nowrap' }}>
              {tab === 'login'
                ? 'Login to access your dashboard'
                : 'Sign up to start optimizing listings'}
            </p>

            {/* Form */}
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

              {tab === 'signup' && (
                <div>
                  <label style={labelStyle}>Full Name</label>
                  <input type="text" required autoComplete="name"
                    value={name} onChange={e => setName(e.target.value)}
                    placeholder="Enter your full name"
                    style={inputStyle} onFocus={onFocus} onBlur={onBlur}
                  />
                </div>
              )}

              <div>
                <label style={labelStyle}>
                  {tab === 'login' ? 'Username' : 'Email Address'}
                </label>
                <input type="email" required autoComplete="email"
                  value={email} onChange={e => setEmail(e.target.value)}
                  placeholder={tab === 'login' ? 'Enter your username' : 'Enter your email'}
                  style={inputStyle} onFocus={onFocus} onBlur={onBlur}
                />
              </div>

              <div>
                <label style={labelStyle}>Password</label>
                <div style={{ position: 'relative' }}>
                  <input type={showPass ? 'text' : 'password'} required
                    autoComplete={tab === 'signup' ? 'new-password' : 'current-password'}
                    value={password} onChange={e => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    style={{ ...inputStyle, paddingRight: 48 }}
                    onFocus={onFocus} onBlur={onBlur}
                  />
                  <button type="button" onClick={() => setShowPass(s => !s)} style={{
                    position: 'absolute', right: 14, top: '50%', transform: 'translateY(-50%)',
                    background: 'none', border: 'none', cursor: 'pointer',
                    color: '#9CA3AF', display: 'flex', padding: 0,
                  }}>
                    {showPass ? <EyeOffIcon/> : <EyeIcon/>}
                  </button>
                </div>
              </div>

              {error && (
                <div style={{
                  padding: '12px 14px', borderRadius: 8,
                  background: '#FEF2F2', border: '1px solid #FECACA',
                  fontSize: 14, color: '#DC2626', lineHeight: 1.5,
                }}>
                  {error}
                </div>
              )}

              <button type="submit" disabled={loading} style={{
                width: '100%', height: 60, marginTop: 8,
                borderRadius: 10, border: 'none',
                background: loading ? '#93C5FD' : '#2874f0',
                color: '#fff', fontSize: 17, fontWeight: 700,
                cursor: loading ? 'not-allowed' : 'pointer',
                boxShadow: loading ? 'none' : '0 4px 16px rgba(40,116,240,0.42)',
                display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
                transition: 'background 0.15s, box-shadow 0.15s',
                fontFamily: 'inherit', letterSpacing: '0.01em',
              }}
              onMouseEnter={e => { if (!loading) { e.currentTarget.style.background = '#1a65d8'; e.currentTarget.style.boxShadow = '0 6px 22px rgba(40,116,240,0.52)' }}}
              onMouseLeave={e => { if (!loading) { e.currentTarget.style.background = '#2874f0'; e.currentTarget.style.boxShadow = '0 4px 16px rgba(40,116,240,0.42)' }}}>
                {loading
                  ? <><span style={{
                      width: 18, height: 18, borderRadius: '50%',
                      border: '2.5px solid rgba(255,255,255,0.35)', borderTopColor: '#fff',
                      animation: 'spin 0.7s linear infinite', display: 'block',
                    }}/>{tab === 'signup' ? 'Creating account…' : 'Signing in…'}</>
                  : tab === 'login' ? 'Login' : 'Sign Up'
                }
              </button>
            </form>

            {/* Bottom links */}
            <div style={{ marginTop: 24, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12 }}>
              <p style={{ fontSize: 16, color: '#6B7280', textAlign: 'center' }}>
                {tab === 'login' ? "Don't have an account? " : 'Already have an account? '}
                <button onClick={() => switchTab(tab === 'login' ? 'signup' : 'login')} style={{
                  color: '#2874f0', fontWeight: 700, background: 'none',
                  border: 'none', cursor: 'pointer', fontSize: 16,
                  padding: 0, fontFamily: 'inherit',
                }}>
                  {tab === 'login' ? 'Sign Up' : 'Sign In'}
                </button>
              </p>
              {tab === 'login' && (
                <button style={{
                  color: '#9CA3AF', background: 'none', border: 'none',
                  cursor: 'pointer', fontSize: 14, fontFamily: 'inherit',
                }}>
                  Reset Password
                </button>
              )}
            </div>

            {/* ── Social proof ── */}
            <div style={{
              marginTop: 28, paddingTop: 22,
              borderTop: '1px solid #F3F4F6',
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 12,
            }}>
              {/* Avatar stack */}
              <div style={{ display: 'flex' }}>
                {['#2874f0','#06B6D4','#8B5CF6','#F59E0B'].map((c, i) => (
                  <div key={i} style={{
                    width: 28, height: 28, borderRadius: '50%',
                    background: c, border: '2px solid #fff',
                    marginLeft: i === 0 ? 0 : -8,
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: 11, fontWeight: 700, color: '#fff',
                    boxShadow: '0 1px 4px rgba(0,0,0,0.15)',
                  }}>
                    {['S','M','R','A'][i]}
                  </div>
                ))}
              </div>
              <div>
                <div style={{ fontSize: 13, fontWeight: 700, color: '#111827' }}>
                  Avg. listing score improvement
                </div>
                <div style={{ fontSize: 11.5, color: '#9CA3AF', marginTop: 1 }}>
                  +52 pts per listing · in under 60 seconds
                </div>
              </div>
            </div>

          </div>
        </div>

      </div>
    </>
  )
}

/* ── Shared styles ── */
const inputStyle = {
  width: '100%', height: 52,
  padding: '0 16px',
  border: '1.5px solid #E5E7EB',
  borderRadius: 9, fontSize: 16,
  color: '#111827', background: '#F9FAFB',
  outline: 'none', fontFamily: 'inherit',
  transition: 'border-color 0.15s, box-shadow 0.15s, background 0.15s',
}
const labelStyle = {
  display: 'block', fontSize: 15,
  fontWeight: 600, color: '#374151',
  marginBottom: 7,
}
function onFocus(e) {
  e.target.style.borderColor = '#2874f0'
  e.target.style.background  = '#fff'
  e.target.style.boxShadow   = '0 0 0 3px rgba(40,116,240,0.10)'
}
function onBlur(e) {
  e.target.style.borderColor = '#E5E7EB'
  e.target.style.background  = '#F9FAFB'
  e.target.style.boxShadow   = 'none'
}
