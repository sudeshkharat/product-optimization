import { useState, useEffect, useCallback } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// ── Colours ─────────────────────────────────────────────────────────────────
const C = {
  bg:      '#060e1c',
  surface: '#0d1b2e',
  card:    '#111f35',
  border:  'rgba(96,165,250,0.14)',
  blue:    '#2563EB',
  lblue:   '#60a5fa',
  text:    '#e2e8f0',
  muted:   'rgba(226,232,240,0.45)',
  green:   '#4ade80',
  red:     '#f87171',
  amber:   '#60a5fa',   // replaced amber with blue per app palette
}

// Step icon / colour map
const STEP_META = {
  extract:     { icon: '📡', label: 'eBay Extract',   color: '#60a5fa' },
  metadata:    { icon: '🧠', label: 'LLM Metadata',   color: '#a78bfa' },
  category:    { icon: '🗂️', label: 'FAISS Category', color: '#34d399' },
  scoring:     { icon: '📊', label: 'Python Score',   color: '#60a5fa' },
  audit:       { icon: '🔍', label: 'LLM Audit',      color: '#fbbf24' },
  tavily1:     { icon: '🌐', label: 'Tavily #1',      color: '#60a5fa' },
  tavily2:     { icon: '🌐', label: 'Tavily #2',      color: '#60a5fa' },
  fill:        { icon: '✏️', label: 'Spec Fill',      color: '#34d399' },
  title:       { icon: '✍️', label: 'Title Opt.',     color: '#a78bfa' },
  description: { icon: '📝', label: 'Desc Opt.',      color: '#a78bfa' },
}

// ── Utility helpers ──────────────────────────────────────────────────────────
function JsonTree({ data, depth = 0 }) {
  const [open, setOpen] = useState(depth < 2)
  if (data === null || data === undefined)
    return <span style={{ color: C.muted }}>null</span>
  if (typeof data === 'boolean')
    return <span style={{ color: data ? C.green : C.red }}>{String(data)}</span>
  if (typeof data !== 'object')
    return <span style={{ color: typeof data === 'number' ? '#93c5fd' : C.text }}>{JSON.stringify(data)}</span>

  const isArr = Array.isArray(data)
  const keys  = Object.keys(data)
  if (keys.length === 0)
    return <span style={{ color: C.muted }}>{isArr ? '[]' : '{}'}</span>

  return (
    <span>
      <button
        onClick={() => setOpen(o => !o)}
        style={{ background: 'none', border: 'none', cursor: 'pointer',
                 color: C.lblue, fontSize: 12, padding: '0 2px', fontFamily: 'JetBrains Mono, monospace' }}
      >
        {open ? '▾' : '▸'} {isArr ? `[${keys.length}]` : `{${keys.length}}`}
      </button>
      {open && (
        <div style={{ marginLeft: 16, borderLeft: `1px solid ${C.border}`, paddingLeft: 8 }}>
          {keys.map(k => (
            <div key={k} style={{ marginBottom: 2 }}>
              <span style={{ color: C.lblue, fontFamily: 'JetBrains Mono, monospace', fontSize: 12 }}>
                {isArr ? '' : `${k}: `}
              </span>
              <JsonTree data={data[k]} depth={depth + 1} />
            </div>
          ))}
        </div>
      )}
    </span>
  )
}

function StepCard({ step, index }) {
  const [open, setOpen] = useState(false)
  const meta = STEP_META[step.step] || { icon: '⚙️', label: step.step, color: C.lblue }
  const phase2 = step.phase === 'stage2'

  return (
    <div style={{
      background: C.card, border: `1px solid ${C.border}`,
      borderRadius: 12, overflow: 'hidden', marginBottom: 10,
    }}>
      {/* Header row */}
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          width: '100%', display: 'flex', alignItems: 'center', gap: 12,
          padding: '13px 16px', background: 'none', border: 'none', cursor: 'pointer',
          textAlign: 'left',
        }}
      >
        {/* Step number badge */}
        <div style={{
          width: 28, height: 28, borderRadius: 8, flexShrink: 0,
          background: 'rgba(37,99,235,0.18)', border: `1px solid ${C.border}`,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 11, fontWeight: 700, color: C.lblue, fontFamily: 'JetBrains Mono, monospace',
        }}>
          {String(index + 1).padStart(2, '0')}
        </div>

        {/* Icon */}
        <span style={{ fontSize: 18 }}>{meta.icon}</span>

        {/* Labels */}
        <div style={{ flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 14, fontWeight: 700, color: C.text }}>{step.label}</span>
            <span style={{
              fontSize: 10, fontWeight: 700, padding: '2px 7px', borderRadius: 20,
              background: phase2 ? 'rgba(52,211,153,0.12)' : 'rgba(96,165,250,0.12)',
              color: phase2 ? '#34d399' : C.lblue, letterSpacing: '0.06em', textTransform: 'uppercase',
            }}>
              {phase2 ? 'Stage 2' : 'Stage 1'}
            </span>
          </div>
          <div style={{ fontSize: 12, color: C.muted, marginTop: 2 }}>{step.description}</div>
        </div>

        {/* Expand chevron */}
        <span style={{ color: C.muted, fontSize: 14, transition: 'transform 0.2s',
                       transform: open ? 'rotate(180deg)' : 'none' }}>▾</span>
      </button>

      {/* Expanded body */}
      {open && (
        <div style={{ borderTop: `1px solid ${C.border}`, padding: '14px 16px' }}>
          {/* Input */}
          {step.input && Object.keys(step.input).length > 0 && (
            <section style={{ marginBottom: 16 }}>
              <div style={{
                fontSize: 10, fontWeight: 700, letterSpacing: '0.08em',
                textTransform: 'uppercase', color: '#a78bfa', marginBottom: 8,
              }}>
                ▶ INPUT
              </div>
              <div style={{
                background: '#080f24', borderRadius: 8, padding: '10px 14px',
                border: '1px solid rgba(167,139,250,0.15)', fontSize: 12,
                fontFamily: 'JetBrains Mono, monospace', lineHeight: 1.6,
              }}>
                <JsonTree data={step.input} />
              </div>
            </section>
          )}

          {/* Output */}
          {step.output && Object.keys(step.output).length > 0 && (
            <section style={{ marginBottom: step.context ? 16 : 0 }}>
              <div style={{
                fontSize: 10, fontWeight: 700, letterSpacing: '0.08em',
                textTransform: 'uppercase', color: C.green, marginBottom: 8,
              }}>
                ◀ OUTPUT
              </div>
              <div style={{
                background: '#080f24', borderRadius: 8, padding: '10px 14px',
                border: '1px solid rgba(74,222,128,0.15)', fontSize: 12,
                fontFamily: 'JetBrains Mono, monospace', lineHeight: 1.6,
              }}>
                <JsonTree data={step.output} />
              </div>
            </section>
          )}

          {/* Context (Tavily sources) */}
          {step.context && Array.isArray(step.context) && step.context.length > 0 && (
            <section>
              <div style={{
                fontSize: 10, fontWeight: 700, letterSpacing: '0.08em',
                textTransform: 'uppercase', color: '#60a5fa', marginBottom: 8, marginTop: 16,
              }}>
                🌐 CONTEXT SOURCES ({step.context.length})
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {step.context.map((s, i) => (
                  <a key={i} href={s.url} target="_blank" rel="noopener noreferrer"
                    style={{
                      display: 'flex', alignItems: 'flex-start', gap: 10, padding: '8px 12px',
                      background: '#080f24', borderRadius: 8,
                      border: '1px solid rgba(96,165,250,0.15)',
                      textDecoration: 'none',
                    }}
                  >
                    <span style={{ fontSize: 11, color: C.lblue, fontFamily: 'monospace', flexShrink: 0 }}>{i+1}.</span>
                    <div>
                      <div style={{ fontSize: 12, color: C.text, fontWeight: 600, lineHeight: 1.3 }}>
                        {s.title || s.url}
                      </div>
                      <div style={{ fontSize: 11, color: C.muted, marginTop: 2, wordBreak: 'break-all' }}>{s.url}</div>
                      {s.preview && (
                        <div style={{ fontSize: 11, color: C.muted, marginTop: 4, lineHeight: 1.5, fontStyle: 'italic' }}>
                          {s.preview.slice(0, 160)}…
                        </div>
                      )}
                    </div>
                  </a>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  )
}

// ── Verification tab ─────────────────────────────────────────────────────────
function VerifyBadge({ verified, confidence }) {
  if (verified === true)  return (
    <span style={{ color: '#4ade80', fontSize: 12, fontWeight: 700 }}>✅ Verified</span>
  )
  if (verified === false) return (
    <span style={{ color: '#f87171', fontSize: 12, fontWeight: 700 }}>❌ Contradicted</span>
  )
  return (
    <span style={{ color: confidence === 'not_found' ? C.muted : '#fbbf24',
                   fontSize: 12, fontWeight: 700 }}>
      {confidence === 'not_found' ? '⚪ Not Found' : '⚠️ Uncertain'}
    </span>
  )
}

function TitleCheckRow({ check }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'flex-start', gap: 10,
      padding: '8px 0', borderBottom: `1px solid ${C.border}`,
    }}>
      <span style={{ fontSize: 14, flexShrink: 0 }}>{check.ok ? '✅' : '❌'}</span>
      <div>
        <div style={{ fontSize: 13, fontWeight: 600, color: C.text }}>{check.label}</div>
        <div style={{ fontSize: 12, color: check.ok ? C.muted : '#f87171', marginTop: 2 }}>{check.note}</div>
      </div>
    </div>
  )
}

function VerifyTab({ jobId, token }) {
  const [loading, setLoading]   = useState(false)
  const [result,  setResult]    = useState(null)
  const [error,   setError]     = useState('')

  async function runVerify() {
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await fetch(`${API}/api/optimize/${jobId}/verify`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!r.ok) throw new Error((await r.json()).detail || `HTTP ${r.status}`)
      setResult(await r.json())
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const verifications = result?.verifications || {}
  const vKeys = Object.keys(verifications)
  const allVerified = vKeys.filter(k => verifications[k].verified === true).length
  const allFailed   = vKeys.filter(k => verifications[k].verified === false).length

  return (
    <div>
      {/* Title formula check */}
      {result?.title_check && (
        <div style={{
          background: C.card, border: `1px solid ${C.border}`,
          borderRadius: 12, padding: '16px', marginBottom: 16,
        }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: C.text, marginBottom: 12 }}>
            Title Formula Check
          </div>
          <div style={{
            fontFamily: 'JetBrains Mono, monospace', fontSize: 13,
            color: '#60a5fa', background: '#080f24', padding: '8px 12px',
            borderRadius: 8, marginBottom: 12, wordBreak: 'break-all',
          }}>
            "{result.title_check.title}" &nbsp;
            <span style={{ color: C.muted }}>({result.title_check.char_count}/80 chars)</span>
          </div>
          {(result.title_check.checks || []).map((c, i) => (
            <TitleCheckRow key={i} check={c} />
          ))}
        </div>
      )}

      {/* Spec verification */}
      {result && (
        <div style={{
          background: C.card, border: `1px solid ${C.border}`,
          borderRadius: 12, padding: '16px', marginBottom: 16,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <div style={{ fontSize: 13, fontWeight: 700, color: C.text }}>
              Spec Verification
              <span style={{ fontSize: 12, color: C.muted, fontWeight: 400, marginLeft: 8 }}>
                ({result.sources_used} Tavily sources)
              </span>
            </div>
            {vKeys.length > 0 && (
              <div style={{ display: 'flex', gap: 10 }}>
                <span style={{ fontSize: 12, color: '#4ade80', fontWeight: 700 }}>✅ {allVerified}</span>
                <span style={{ fontSize: 12, color: '#f87171', fontWeight: 700 }}>❌ {allFailed}</span>
                <span style={{ fontSize: 12, color: C.muted, fontWeight: 700 }}>⚪ {vKeys.length - allVerified - allFailed}</span>
              </div>
            )}
          </div>

          {vKeys.length === 0 ? (
            <div style={{ fontSize: 13, color: C.muted, padding: '12px 0' }}>
              {result.summary || 'No specs to verify. Run "Full Optimization" to fill specs first.'}
            </div>
          ) : (
            vKeys.map(k => {
              const v = verifications[k]
              return (
                <div key={k} style={{
                  padding: '10px 0', borderBottom: `1px solid ${C.border}`,
                  display: 'grid', gridTemplateColumns: '1fr auto', gap: 12, alignItems: 'start',
                }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                      <span style={{ fontSize: 13, fontWeight: 700, color: C.text }}>{k}</span>
                      <span style={{
                        fontFamily: 'JetBrains Mono, monospace', fontSize: 12,
                        color: '#60a5fa', background: 'rgba(96,165,250,0.1)',
                        padding: '2px 8px', borderRadius: 6,
                      }}>
                        {typeof v.value === 'object' ? JSON.stringify(v.value) : String(v.value)}
                      </span>
                    </div>
                    <div style={{ fontSize: 12, color: C.muted, lineHeight: 1.5 }}>{v.note}</div>
                    {v.source_url && (
                      <a href={v.source_url} target="_blank" rel="noopener noreferrer"
                        style={{ fontSize: 11, color: '#60a5fa', textDecoration: 'none', marginTop: 4, display: 'block' }}>
                        🔗 {v.source_url.slice(0, 60)}…
                      </a>
                    )}
                  </div>
                  <VerifyBadge verified={v.verified} confidence={v.confidence} />
                </div>
              )
            })
          )}

          {result.summary && vKeys.length > 0 && (
            <div style={{ marginTop: 12, fontSize: 13, color: C.muted, fontStyle: 'italic' }}>
              {result.summary}
            </div>
          )}
        </div>
      )}

      {/* Tavily sources used */}
      {result?.sources?.length > 0 && (
        <div style={{
          background: C.card, border: `1px solid ${C.border}`,
          borderRadius: 12, padding: '16px',
        }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: C.text, marginBottom: 10 }}>
            Reference Sources
          </div>
          {result.sources.map((s, i) => (
            <a key={i} href={s.url} target="_blank" rel="noopener noreferrer"
              style={{
                display: 'flex', gap: 10, padding: '7px 0',
                borderBottom: i < result.sources.length - 1 ? `1px solid ${C.border}` : 'none',
                textDecoration: 'none',
              }}
            >
              <span style={{ fontSize: 12, color: C.lblue, fontFamily: 'monospace', flexShrink: 0 }}>{i+1}.</span>
              <div>
                <div style={{ fontSize: 12, color: C.text, fontWeight: 600 }}>{s.title || s.url}</div>
                <div style={{ fontSize: 11, color: C.muted, wordBreak: 'break-all' }}>{s.url}</div>
              </div>
            </a>
          ))}
        </div>
      )}

      {/* Run button / error */}
      {error && (
        <div style={{ fontSize: 13, color: '#f87171', padding: '10px 0' }}>❌ {error}</div>
      )}

      <button
        onClick={runVerify}
        disabled={loading}
        style={{
          marginTop: 16, width: '100%', padding: '12px', borderRadius: 10,
          background: loading ? '#0d1b2e' : 'linear-gradient(135deg, #2563EB, #3B82F6)',
          color: loading ? C.muted : '#fff', border: `1.5px solid ${loading ? C.border : '#1d4ed8'}`,
          fontWeight: 700, fontSize: 14, cursor: loading ? 'not-allowed' : 'pointer',
          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
        }}
      >
        {loading ? (
          <>
            <span style={{ display: 'inline-block', width: 14, height: 14, border: '2px solid rgba(255,255,255,0.2)',
                           borderTopColor: '#60a5fa', borderRadius: '50%',
                           animation: 'spin 0.8s linear infinite' }} />
            Running Tavily Verification…
          </>
        ) : (
          <>{result ? '🔄 Re-run Verification' : '🔍 Run Optimization Verification'}</>
        )}
      </button>
    </div>
  )
}

// ── Main component ───────────────────────────────────────────────────────────
export default function AdminPipelinePanel({ jobId, token }) {
  const [activeTab, setActiveTab] = useState('trace')
  const [trace, setTrace]         = useState(null)
  const [summary, setSummary]     = useState(null)
  const [loading, setLoading]     = useState(false)
  const [error, setError]         = useState('')

  const loadTrace = useCallback(async () => {
    if (!jobId) return
    setLoading(true); setError('')
    try {
      const r = await fetch(`${API}/api/optimize/${jobId}/trace`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!r.ok) throw new Error((await r.json()).detail || `HTTP ${r.status}`)
      const data = await r.json()
      setTrace(data.trace || [])
      setSummary(data.summary || null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [jobId, token])

  useEffect(() => { loadTrace() }, [loadTrace])

  const tabs = [
    { key: 'trace',  label: '📋 Pipeline Trace' },
    { key: 'verify', label: '🔍 Verify Output' },
  ]

  return (
    <div style={{
      background: C.bg, minHeight: '100%',
      color: C.text, fontFamily: 'Inter, system-ui, sans-serif',
      padding: '20px',
    }}>
      <style>{`
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
      `}</style>

      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
        <div>
          <div style={{ fontSize: 18, fontWeight: 800, color: '#fff', letterSpacing: '-0.02em' }}>
            🔬 Admin Debug Panel
          </div>
          {summary && (
            <div style={{ fontSize: 12, color: C.muted, marginTop: 4 }}>
              Job · {summary.item_id || jobId?.slice(0, 8)}
              {summary.original_score !== null &&
                <span style={{ color: C.lblue, marginLeft: 10 }}>Score: {summary.original_score}/100</span>}
              {summary.tavily_docs_count > 0 &&
                <span style={{ color: '#34d399', marginLeft: 10 }}>{summary.tavily_docs_count} Tavily docs</span>}
            </div>
          )}
        </div>
        <button
          onClick={loadTrace}
          style={{
            padding: '7px 14px', borderRadius: 8, fontSize: 12, fontWeight: 600,
            background: 'rgba(37,99,235,0.15)', border: `1px solid ${C.border}`,
            color: C.lblue, cursor: 'pointer',
          }}
        >
          🔄 Refresh
        </button>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 20, background: C.surface,
                    borderRadius: 10, padding: 4, border: `1px solid ${C.border}` }}>
        {tabs.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)} style={{
            flex: 1, padding: '8px 12px', borderRadius: 7, border: 'none',
            background: activeTab === t.key ? 'rgba(37,99,235,0.35)' : 'transparent',
            color: activeTab === t.key ? '#fff' : C.muted,
            fontWeight: activeTab === t.key ? 700 : 500,
            fontSize: 13, cursor: 'pointer', transition: 'all 0.15s',
          }}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'trace' && (
        <>
          {loading && (
            <div style={{ textAlign: 'center', padding: '40px 0', color: C.muted, fontSize: 14 }}>
              <div style={{ display: 'inline-block', width: 20, height: 20,
                            border: '2px solid rgba(255,255,255,0.1)', borderTopColor: '#60a5fa',
                            borderRadius: '50%', animation: 'spin 0.8s linear infinite',
                            marginBottom: 12 }} />
              <div>Loading pipeline trace…</div>
            </div>
          )}
          {error && (
            <div style={{ color: '#f87171', fontSize: 13, padding: '16px',
                          background: 'rgba(248,113,113,0.08)', borderRadius: 10,
                          border: '1px solid rgba(248,113,113,0.2)' }}>
              ❌ {error}
              {error.includes('expired') && (
                <div style={{ marginTop: 8, color: C.muted, fontSize: 12 }}>
                  Tip: The backend drops job state on restart. Re-analyze the listing to regenerate the trace.
                </div>
              )}
            </div>
          )}
          {!loading && trace && trace.length === 0 && (
            <div style={{ textAlign: 'center', padding: '40px 0', color: C.muted, fontSize: 13 }}>
              No trace data yet. Analyze a listing to populate the pipeline trace.
            </div>
          )}
          {!loading && trace && trace.length > 0 && (
            <>
              {/* Legend */}
              <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 16 }}>
                {[
                  { label: 'Stage 1: Scoring', color: C.lblue },
                  { label: 'Stage 2: Optimization', color: '#34d399' },
                ].map(l => (
                  <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <div style={{ width: 8, height: 8, borderRadius: '50%', background: l.color }} />
                    <span style={{ fontSize: 12, color: C.muted }}>{l.label}</span>
                  </div>
                ))}
                <span style={{ fontSize: 12, color: C.muted, marginLeft: 'auto' }}>
                  {trace.length} steps · click to expand
                </span>
              </div>
              {trace.map((step, i) => (
                <StepCard key={`${step.step}-${step.phase}-${i}`} step={step} index={i} />
              ))}
            </>
          )}
        </>
      )}

      {activeTab === 'verify' && (
        <VerifyTab jobId={jobId} token={token} />
      )}
    </div>
  )
}
