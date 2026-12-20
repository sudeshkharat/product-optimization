import { useState, useRef, useEffect } from 'react'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

/* ── RevBoost Speedometer Avatar (matches sidebar logo) ── */
function SpeedoAvatar({ size = 28, uid = 'x' }) {
  const gBlue = `cb_blue_${uid}`, gFace = `cb_face_${uid}`
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" fill="none"
      style={{ flexShrink: 0, borderRadius: 8, background: '#080f24', boxShadow: '0 0 0 1.5px rgba(37,99,235,0.4)' }}>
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
      <circle cx="50" cy="48" r="44" stroke="#1a2a3a" strokeWidth="3.5" fill="none"/>
      <circle cx="50" cy="48" r="41" stroke="#334155" strokeWidth="1" fill="none"/>
      <circle cx="50" cy="48" r="38.5" fill={`url(#${gFace})`}/>
      <path d="M 17 67 A 38 38 0 1 1 83 67" stroke="#141f2e" strokeWidth="8" strokeLinecap="round" fill="none"/>
      <path d="M 17 67 A 38 38 0 1 1 83 67" stroke="#263447" strokeWidth="5.5" strokeLinecap="round" fill="none"/>
      <path d="M 17 67 A 38 38 0 0 1 69 15" stroke={`url(#${gBlue})`} strokeWidth="5.5" strokeLinecap="round" fill="none"/>
      <line x1="50" y1="6"  x2="50" y2="12" stroke="#4f6580" strokeWidth="2"/>
      <line x1="71" y1="12" x2="68" y2="17" stroke="#2563EB" strokeWidth="2.5"/>
      <line x1="47" y1="54" x2="66" y2="20" stroke={`url(#${gBlue})`} strokeWidth="2.8" strokeLinecap="round"/>
      <circle cx="50" cy="48" r="6.5" fill="#080f24" stroke="#2563EB" strokeWidth="2.2"/>
      <circle cx="50" cy="48" r="2.5" fill="#93c5fd"/>
    </svg>
  )
}

const TOOL_LABELS = {
  get_listing_state:       'Reading listing data',
  get_audit_report:        'Reading audit report',
  re_optimize_title:       'Re-optimizing title',
  re_optimize_description: 'Re-optimizing description',
  compare_versions:        'Comparing versions',
  search_ebay_knowledge:   'Searching eBay knowledge base',
}

function scoreColor(v) { return v >= 70 ? '#10B981' : v >= 40 ? '#F59E0B' : '#EF4444' }

const SendIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
    <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
  </svg>
)

/* ── Suggestion chips — 4 max, flat ── */
const SUGGESTIONS = [
  'Why did my title score low?',
  'What specs are still missing?',
  'Re-optimize my title',
  'Show me the biggest opportunities',
]

function buildSuggestions(scoreData) {
  if (!scoreData?.breakdown) return SUGGESTIONS.slice(0, 4)
  const { title, item_specs } = scoreData.breakdown
  const out = []
  if (title?.score < 20)       out.push('Why did my title score low?')
  if (item_specs?.score < 20)  out.push('What specs are still missing?')
  out.push('Re-optimize my title')
  out.push('Show me the biggest opportunities')
  if (out.length < 4) out.push('How do I rank higher on eBay?')
  return out.slice(0, 4)
}

/* ── Score context strip ── */
function ContextStrip({ scoreData }) {
  if (!scoreData) return null
  const overall = Math.round(scoreData.health_score)
  const { title, description, category, item_specs } = scoreData.breakdown
  const color = scoreColor(overall)

  return (
    <div style={{
      background: '#F8FAFC', borderRadius: 12,
      border: '1px solid rgba(15,23,42,0.07)',
      padding: '14px 16px', marginBottom: 20,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
          Listing Context
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '3px 10px', borderRadius: 20, background: `${color}14`, border: `1px solid ${color}28` }}>
          <span style={{ fontSize: 13, fontWeight: 800, color, fontFamily: 'JetBrains Mono, monospace' }}>{overall}</span>
          <span style={{ fontSize: 10, color: '#94A3B8' }}>/100</span>
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 16px' }}>
        {[
          { label: 'Title',    score: title.score,       max: 30 },
          { label: 'Specs',    score: item_specs.score,  max: 30 },
          { label: 'Descr.',   score: description.score, max: 20 },
          { label: 'Category', score: category.score,    max: 20 },
        ].map(({ label, score, max }) => {
          const pct = Math.round((score / max) * 100)
          const col = scoreColor(pct)
          return (
            <div key={label}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                <span style={{ fontSize: 10, fontWeight: 600, color: '#94A3B8', textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</span>
                <span style={{ fontSize: 10, fontFamily: 'JetBrains Mono, monospace', fontWeight: 700, color: col }}>{score}/{max}</span>
              </div>
              <div style={{ height: 3, background: '#F1F5F9', borderRadius: 3, overflow: 'hidden' }}>
                <div style={{ width: `${pct}%`, height: '100%', background: col, borderRadius: 3 }}/>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ── Message bubble ── */
function MessageBubble({ msg }) {
  const isUser = msg.role === 'user'
  const [thinkOpen, setThinkOpen] = useState(false)

  return (
    <div style={{ display: 'flex', gap: 10, flexDirection: isUser ? 'row-reverse' : 'row', animation: 'fadeIn 0.2s ease-out both' }}>

      {/* Avatar */}
      {isUser ? (
        <div style={{
          width: 28, height: 28, borderRadius: '50%', flexShrink: 0, marginTop: 2,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 10, fontWeight: 700, background: '#2563EB', color: '#fff',
        }}>
          U
        </div>
      ) : (
        <SpeedoAvatar size={28} uid="msg"/>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxWidth: '80%', alignItems: isUser ? 'flex-end' : 'flex-start' }}>

        {/* Thinking trace */}
        {msg.thinking && (
          <button onClick={() => setThinkOpen(o => !o)}
            style={{
              fontSize: 11, color: thinkOpen ? '#7C3AED' : '#94A3B8',
              background: 'none', border: 'none', cursor: 'pointer',
              display: 'flex', alignItems: 'center', gap: 4, padding: 0,
            }}>
            <span>{thinkOpen ? '▾' : '▸'}</span>
            {thinkOpen ? 'Hide reasoning' : 'Show reasoning'}
          </button>
        )}
        {msg.thinking && thinkOpen && (
          <div style={{
            padding: '10px 12px', borderRadius: 10, fontSize: 11,
            fontFamily: 'JetBrains Mono, monospace', whiteSpace: 'pre-wrap',
            maxHeight: 180, overflowY: 'auto', lineHeight: 1.6,
            background: '#F5F3FF', border: '1px solid #DDD6FE', color: '#7C3AED',
          }}>
            {msg.thinking}
          </div>
        )}

        {/* Tool call pills */}
        {msg.tools?.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {msg.tools.map((t, i) => (
              <span key={i} style={{
                display: 'inline-flex', alignItems: 'center', gap: 5,
                padding: '3px 10px', borderRadius: 20, fontSize: 11, fontWeight: 500,
                ...(t.done
                  ? { background: '#F0FDF4', border: '1px solid #BBF7D0', color: '#059669' }
                  : { background: '#F8FAFC', border: '1px solid #E2E8F0', color: '#94A3B8' }),
              }}>
                {!t.done && <span style={{ width: 6, height: 6, borderRadius: '50%', border: '1.5px solid #94A3B8', borderTopColor: '#2874f0', animation: 'spin 0.7s linear infinite', display: 'block' }}/>}
                {t.done && '✓ '}
                {TOOL_LABELS[t.name] || t.name}
              </span>
            ))}
          </div>
        )}

        {/* Content bubble */}
        {(msg.content || msg.streaming) && (
          <div style={{
            padding: '10px 14px', fontSize: 13.5, lineHeight: 1.7,
            whiteSpace: 'pre-wrap',
            ...(isUser
              ? { background: '#2874f0', color: '#fff', borderRadius: '16px 16px 4px 16px' }
              : { background: '#FFFFFF', color: '#1E293B', borderRadius: '16px 16px 16px 4px', border: '1px solid rgba(15,23,42,0.08)', boxShadow: '0 1px 3px rgba(15,23,42,0.05)' }),
          }}>
            {msg.content}
            {msg.streaming && (
              <span style={{ display: 'inline-block', width: 2, height: 14, marginLeft: 3, background: isUser ? 'rgba(255,255,255,0.6)' : '#2874f0', borderRadius: 1, verticalAlign: 'middle', animation: 'pulseDot 1s ease-in-out infinite' }}/>
            )}
          </div>
        )}

        {msg.ts && !msg.streaming && (
          <span style={{ fontSize: 10, color: '#94A3B8' }}>{msg.ts}</span>
        )}
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════════
   MAIN COMPONENT
══════════════════════════════════════════════════════════════════ */
export default function ChatBot({ jobId, scoreData, auditTrail }) {
  const [messages, setMessages] = useState([])
  const [input,    setInput]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const bottomRef               = useRef(null)
  const inputRef                = useRef(null)
  const abortRef                = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (!jobId) {
    return (
      <div className="d-card" style={{ borderRadius: 16, padding: '48px 32px', textAlign: 'center' }}>
        <div style={{ width: 52, height: 52, borderRadius: 14, background: '#EFF6FF', border: '1px solid #BFDBFE', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 16px', fontSize: 22 }}>
          💬
        </div>
        <h3 style={{ fontSize: 16, fontWeight: 700, color: '#0F172A', marginBottom: 8 }}>AI Listing Assistant</h3>
        <p style={{ fontSize: 13, color: '#64748B', lineHeight: 1.7, maxWidth: 320, margin: '0 auto' }}>
          Analyze a listing first, then come back here to ask questions about scores, specs, and optimizations.
        </p>
      </div>
    )
  }

  const sendMessage = async (text) => {
    const userText = (text || input).trim()
    if (!userText || loading) return

    setInput('')
    const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    setMessages(prev => [...prev, { role: 'user', content: userText, ts }])

    const assistantId = Date.now()
    setMessages(prev => [...prev, { id: assistantId, role: 'assistant', content: '', thinking: '', tools: [], streaming: true, ts: '' }])
    setLoading(true)

    const history = messages.filter(m => m.content).map(m => ({ role: m.role, content: m.content }))
    history.push({ role: 'user', content: userText })

    try {
      const controller = new AbortController()
      abortRef.current = controller
      const token = localStorage.getItem('auth_token')
      const headers = { 'Content-Type': 'application/json' }
      if (token) headers['Authorization'] = `Bearer ${token}`

      const res = await fetch(`${API}/api/chat/${jobId}/stream`, {
        method: 'POST', headers,
        body: JSON.stringify({ message: userText, history: history.slice(0, -1) }),
        signal: controller.signal,
      })

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }))
        throw new Error(err.detail || 'Chat request failed')
      }

      const reader  = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer    = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          let event
          try { event = JSON.parse(line.slice(6)) } catch { continue }

          setMessages(prev => prev.map(m => {
            if (m.id !== assistantId) return m
            if (event.type === 'thinking')   return { ...m, thinking: (m.thinking || '') + event.content }
            if (event.type === 'token')      return { ...m, content: m.content + event.content }
            if (event.type === 'tool_start') return { ...m, tools: [...(m.tools || []), { name: event.name, done: false }] }
            if (event.type === 'tool_end')   return { ...m, tools: (m.tools || []).map(t => t.name === event.name && !t.done ? { ...t, done: true } : t) }
            if (event.type === 'done')       return { ...m, streaming: false, ts: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }
            if (event.type === 'error')      return { ...m, content: `⚠ ${event.content}`, streaming: false }
            return m
          }))
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        setMessages(prev => prev.map(m =>
          m.id === assistantId ? { ...m, content: `⚠ ${err.message}`, streaming: false } : m
        ))
      }
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  const handleKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() }
  }

  const suggestions = buildSuggestions(scoreData)

  return (
    <div className="d-card" style={{ borderRadius: 16, display: 'flex', flexDirection: 'column', height: 'calc(100vh - 18rem)', minHeight: 520 }}>

      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '16px 20px', borderBottom: '1px solid rgba(15,23,42,0.07)' }}>
        <SpeedoAvatar size={36} uid="hdr"/>
        <div>
          <p style={{ fontSize: 14, fontWeight: 700, color: '#0F172A', lineHeight: 1 }}>RevBoost AI</p>
          <p style={{ fontSize: 11, color: '#94A3B8', marginTop: 2 }}>Gemini 2.5 Flash · eBay knowledge base</p>
        </div>
        <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 5 }}>
          <div style={{ width: 6, height: 6, borderRadius: '50%', background: '#10B981' }}/>
          <span style={{ fontSize: 11, color: '#64748B' }}>Ready</span>
        </div>
      </div>

      {/* Messages */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '20px', display: 'flex', flexDirection: 'column', gap: 16 }}>

        {messages.length === 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', flex: 1, gap: 20, paddingBottom: 20 }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 36, marginBottom: 12 }}>💬</div>
              <p style={{ fontSize: 15, fontWeight: 700, color: '#0F172A', marginBottom: 4 }}>Ask RevBoost AI</p>
              <p style={{ fontSize: 13, color: '#94A3B8' }}>Get instant answers about your listing</p>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', maxWidth: 480 }}>
              {suggestions.map(s => (
                <button key={s} onClick={() => sendMessage(s)}
                  style={{
                    fontSize: 13, padding: '9px 18px', borderRadius: 22, cursor: 'pointer',
                    background: '#F8FAFC', border: '1px solid #e4e4e7',
                    color: '#334155', fontWeight: 500, transition: 'all 0.15s',
                  }}
                  onMouseEnter={e => { e.currentTarget.style.background = '#eff6ff'; e.currentTarget.style.borderColor = '#bfdbfe'; e.currentTarget.style.color = '#1D4ED8' }}
                  onMouseLeave={e => { e.currentTarget.style.background = '#F8FAFC'; e.currentTarget.style.borderColor = '#e4e4e7'; e.currentTarget.style.color = '#334155' }}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => <MessageBubble key={msg.id || i} msg={msg}/>)}
        <div ref={bottomRef}/>
      </div>

      {/* Input area */}
      <div style={{ padding: '12px 16px 14px', borderTop: '1px solid rgba(15,23,42,0.07)' }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end' }}>
          <textarea
            ref={inputRef}
            rows={1}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
            placeholder="Ask about scores, specs, optimizations…"
            disabled={loading}
            className="d-input"
            style={{ flex: 1, resize: 'none', fontSize: 13, padding: '10px 14px', lineHeight: 1.55, minHeight: 42, maxHeight: 120, overflowY: 'auto', opacity: loading ? 0.6 : 1 }}
            onInput={e => { e.target.style.height = 'auto'; e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px' }}
          />
          <button
            onClick={() => sendMessage()}
            disabled={!input.trim() || loading}
            style={{
              width: 42, height: 42, borderRadius: 10, flexShrink: 0,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              background: input.trim() && !loading ? '#2874f0' : '#E2E8F0',
              border: 'none',
              cursor: input.trim() && !loading ? 'pointer' : 'not-allowed',
              color: input.trim() && !loading ? '#fff' : '#94A3B8',
              transition: 'all 0.15s',
            }}>
            {loading
              ? <span style={{ width: 14, height: 14, borderRadius: '50%', border: '2px solid #CBD5E1', borderTopColor: '#64748B', animation: 'spin 0.7s linear infinite', display: 'block' }}/>
              : <SendIcon/>
            }
          </button>
        </div>
        <p style={{ fontSize: 10, color: '#CBD5E1', marginTop: 6 }}>Enter to send · Shift+Enter for new line</p>
      </div>
    </div>
  )
}
