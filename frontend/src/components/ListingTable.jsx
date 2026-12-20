import { useState } from 'react'

function normalize(v) {
  if (v == null) return ''
  if (Array.isArray(v)) return v.join(', ')
  return String(v).trim()
}
function isChanged(orig, curr) {
  return normalize(orig) !== normalize(curr) && normalize(curr) !== ''
}

function specImpact(key) {
  const k = key.toLowerCase()
  if (/mpn|oem|oe number|part number|interchange/i.test(k))
    return { label: 'CRITICAL', color: '#DC2626', bg: '#FEF2F2', border: '#FECACA' }
  if (/brand|manufacturer|fitment|year|make|model|placement/i.test(k))
    return { label: 'HIGH', color: '#D97706', bg: '#FFFBEB', border: '#FDE68A' }
  if (/material|finish|color|surface|type|category/i.test(k))
    return { label: 'MEDIUM', color: '#2874f0', bg: '#EFF6FF', border: '#BFDBFE' }
  return { label: 'LOW', color: '#64748B', bg: '#F8FAFC', border: '#E2E8F0' }
}

function CopyBtn({ text }) {
  const [done, setDone] = useState(false)
  return (
    <button
      onClick={() => {
        navigator.clipboard.writeText(text)
        setDone(true)
        setTimeout(() => setDone(false), 2000)
      }}
      style={{
        marginLeft: 8, fontSize: 10, padding: '2px 9px',
        borderRadius: 5, flexShrink: 0, cursor: 'pointer',
        background: done ? '#F0FDF4' : '#F8FAFC',
        border: `1px solid ${done ? '#BBF7D0' : '#E2E8F0'}`,
        color: done ? '#16A34A' : '#64748B',
        transition: 'all 0.2s', fontWeight: 600,
      }}
    >
      {done ? 'Copied' : 'Copy'}
    </button>
  )
}

/* ── Title before/after card ── */
function TitleCard({ original, current }) {
  const origTitle = normalize(original?.title)
  const currTitle = normalize(current?.title)
  const changed   = isChanged(origTitle, currTitle)
  if (!origTitle && !currTitle) return null

  const titleLen = currTitle.length
  const lenColor = titleLen > 80 ? '#DC2626' : titleLen >= 60 ? '#16A34A' : '#D97706'
  const lenBg    = titleLen > 80 ? '#FEF2F2' : titleLen >= 60 ? '#F0FDF4' : '#FFFBEB'

  return (
    <div className="d-card" style={{ borderRadius: 12, overflow: 'hidden' }}>
      <div style={{
        padding: '11px 18px',
        borderBottom: '1px solid #EEF1F7',
        background: '#FAFBFD',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      }}>
        <span className="section-label">Title</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{
            fontSize: 11, fontFamily: 'JetBrains Mono, monospace',
            fontWeight: 700, color: lenColor,
            padding: '2px 8px', borderRadius: 5, background: lenBg,
          }}>
            {titleLen}/80 chars
          </span>
          {changed && (
            <span style={{
              fontSize: 10, fontWeight: 600, padding: '2px 8px',
              borderRadius: 20, background: '#F0FDF4', color: '#16A34A',
              border: '1px solid #BBF7D0',
            }}>
              Updated
            </span>
          )}
        </div>
      </div>

      <div style={{ padding: '16px 18px' }}>
        {changed ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div>
              <p style={{
                fontSize: 10, fontWeight: 700, color: '#94A3B8',
                textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6,
              }}>
                Before
              </p>
              <p style={{ fontSize: 13, color: '#94A3B8', textDecoration: 'line-through', lineHeight: 1.55 }}>
                {origTitle}
              </p>
            </div>
            <div style={{ height: 1, background: '#EEF1F7' }}/>
            <div>
              <p style={{
                fontSize: 10, fontWeight: 700, color: '#16A34A',
                textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6,
              }}>
                After AI Optimization
              </p>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 6 }}>
                <p style={{ fontSize: 13, color: '#0F172A', lineHeight: 1.55, flex: 1, fontWeight: 500 }}>
                  {currTitle}
                </p>
                <CopyBtn text={currTitle}/>
              </div>
            </div>
          </div>
        ) : (
          <p style={{ fontSize: 13, color: '#334155', lineHeight: 1.6 }}>
            {currTitle || origTitle}
          </p>
        )}
      </div>
    </div>
  )
}

/* ── Spec coverage bar ── */
function SpecCoverage({ filled, total }) {
  const pct   = total > 0 ? Math.round((filled / total) * 100) : 0
  const color = pct >= 70 ? '#16A34A' : pct >= 40 ? '#D97706' : '#ff6161'
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 12,
      padding: '10px 18px',
      background: '#FAFBFD',
      borderBottom: '1px solid #EEF1F7',
    }}>
      <span className="section-label">Spec Coverage</span>
      <div style={{ flex: 1, height: 4, background: '#EEF1F7', borderRadius: 99, maxWidth: 100 }}>
        <div style={{
          width: `${pct}%`, height: '100%', borderRadius: 99,
          background: color, transition: 'width 0.8s ease',
        }}/>
      </div>
      <span style={{
        fontSize: 12, fontFamily: 'JetBrains Mono, monospace',
        fontWeight: 700, color,
      }}>
        {filled}/{total}
      </span>
      <span style={{ fontSize: 11, color: '#94A3B8' }}>
        {pct}% filled
      </span>
    </div>
  )
}

/* ── Filter tabs ── */
function FilterTabs({ active, onChange, counts }) {
  const tabs = [
    { id: 'all',       label: 'All',       count: counts.all       },
    { id: 'changed',   label: 'Changed',   count: counts.changed   },
    { id: 'new',       label: 'New',       count: counts.new       },
    { id: 'unchanged', label: 'Unchanged', count: counts.unchanged },
  ]
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 4,
      padding: '10px 16px',
      background: '#FAFBFD',
      borderBottom: '1px solid #EEF1F7',
    }}>
      {tabs.map(t => (
        <button key={t.id} onClick={() => onChange(t.id)}
          style={{
            display: 'flex', alignItems: 'center', gap: 6,
            fontSize: 12, padding: '5px 11px', borderRadius: 7, cursor: 'pointer',
            background: active === t.id ? '#FFFFFF' : 'transparent',
            border: active === t.id ? '1px solid #D1D9E8' : '1px solid transparent',
            color: active === t.id ? '#0F172A' : '#64748B',
            fontWeight: active === t.id ? 600 : 400,
            boxShadow: active === t.id ? '0 1px 3px rgba(15,23,42,0.06)' : 'none',
            transition: 'all 0.12s',
          }}>
          {t.label}
          <span style={{
            fontSize: 10, padding: '0 5px', borderRadius: 4, lineHeight: '18px',
            background: active === t.id ? '#EFF6FF' : '#F1F5F9',
            color: active === t.id ? '#2874f0' : '#94A3B8',
            minWidth: 20, textAlign: 'center', display: 'inline-block',
          }}>
            {t.count}
          </span>
        </button>
      ))}
    </div>
  )
}

/* ── Spec row ── */
function SpecRow({ idx, field, origVal, currVal, showImpact }) {
  const changed = isChanged(origVal, currVal)
  const isNew   = !origVal && currVal
  const dispO   = normalize(origVal)
  const dispC   = normalize(currVal)
  const impact  = specImpact(field)

  return (
    <tr style={{
      background: isNew ? 'rgba(16,185,129,0.035)' : changed ? 'rgba(16,185,129,0.02)' : 'transparent',
      borderLeft: `2px solid ${isNew ? '#26a541' : changed ? '#34D399' : 'transparent'}`,
    }}>
      <td style={{
        padding: '7px 12px', fontSize: 10, color: '#CBD5E1',
        textAlign: 'right', fontFamily: 'JetBrains Mono, monospace',
      }}>
        {String(idx).padStart(2, '0')}
      </td>
      <td style={{ padding: '7px 12px', fontSize: 12, color: '#475569', fontWeight: 500 }}>
        {field}
      </td>
      {showImpact && (
        <td style={{ padding: '7px 12px' }}>
          <span style={{
            fontSize: 9, padding: '2px 7px', borderRadius: 4,
            fontWeight: 700, letterSpacing: '0.04em',
            background: impact.bg, color: impact.color,
            border: `1px solid ${impact.border}`,
          }}>
            {impact.label}
          </span>
        </td>
      )}
      <td style={{
        padding: '7px 12px', fontSize: 12, color: '#94A3B8',
        textDecoration: (changed || isNew) ? 'line-through' : 'none',
        maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
      }}>
        {dispO || <span style={{ color: '#E2E8F0' }}>—</span>}
      </td>
      <td style={{ padding: '7px 12px', fontSize: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <span style={{
            color: isNew ? '#26a541' : changed ? '#059669' : '#64748B',
            fontWeight: (isNew || changed) ? 500 : 400,
            maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            display: 'block',
          }}>
            {dispC || <span style={{ color: '#E2E8F0' }}>—</span>}
          </span>
          {isNew && (
            <span style={{
              marginLeft: 7, fontSize: 9, color: '#16A34A',
              background: '#F0FDF4', padding: '1px 6px', borderRadius: 3,
              border: '1px solid #BBF7D0', fontWeight: 700, flexShrink: 0,
            }}>
              NEW
            </span>
          )}
        </div>
      </td>
    </tr>
  )
}

/* ── Main ── */
export default function ListingTable({ original, current, scoreData }) {
  const [filter,     setFilter]     = useState('all')
  const [showImpact, setShowImpact] = useState(true)

  const allSpecKeys = [...new Set([
    ...Object.keys(original?.item_specs ?? {}),
    ...Object.keys(current?.item_specs  ?? {}),
  ])]

  const specRows = allSpecKeys.map(key => ({
    key,
    origVal: original?.item_specs?.[key],
    currVal: current?.item_specs?.[key],
    changed: isChanged(original?.item_specs?.[key], current?.item_specs?.[key]),
    isNew:   !original?.item_specs?.[key] && current?.item_specs?.[key],
  }))

  const counts = {
    all:       specRows.length,
    changed:   specRows.filter(r => r.changed && !r.isNew).length,
    new:       specRows.filter(r => r.isNew).length,
    unchanged: specRows.filter(r => !r.changed).length,
  }

  const filteredRows = specRows.filter(r => {
    if (filter === 'changed')   return r.changed && !r.isNew
    if (filter === 'new')       return r.isNew
    if (filter === 'unchanged') return !r.changed
    return true
  })

  const specIssues    = scoreData?.breakdown?.item_specs?.issues ?? []
  const coverageMatch = specIssues.map(i => i.match(/(\d+)\/(\d+)\s+item specifics filled/)).find(Boolean)
  const filledCountLocal = allSpecKeys.filter(k => {
    const v = current?.item_specs?.[k]; return v != null && String(v).trim() !== ''
  }).length
  const filledCount   = coverageMatch ? parseInt(coverageMatch[1]) : filledCountLocal
  const coverageTotal = coverageMatch ? parseInt(coverageMatch[2]) : allSpecKeys.length

  const changedCount = [
    isChanged(original?.title, current?.title)               ? 1 : 0,
    isChanged(original?.category, current?.category)         ? 1 : 0,
    isChanged(original?.description, current?.description)   ? 1 : 0,
    ...specRows.map(r => r.changed ? 1 : 0),
  ].reduce((a, b) => a + b, 0)

  const ImpactCell = ({ type }) => {
    const maps = {
      HIGH:   { label: 'HIGH',   color: '#D97706', bg: '#FFFBEB', border: '#FDE68A' },
      MEDIUM: { label: 'MEDIUM', color: '#2874f0', bg: '#EFF6FF', border: '#BFDBFE' },
    }
    const imp = maps[type]
    return (
      <span style={{
        fontSize: 9, padding: '2px 7px', borderRadius: 4, fontWeight: 700,
        background: imp.bg, color: imp.color, border: `1px solid ${imp.border}`,
      }}>
        {imp.label}
      </span>
    )
  }

  return (
    <div className="animate-fadeIn" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>

      {/* Title card */}
      <TitleCard original={original} current={current}/>

      {/* Spec table */}
      <div className="d-card" style={{ borderRadius: 12, overflow: 'hidden' }}>

        {/* Header */}
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '12px 18px',
          background: '#FAFBFD',
          borderBottom: '1px solid #EEF1F7',
        }}>
          <span className="section-label">Item Specifics</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <label style={{
              display: 'flex', alignItems: 'center', gap: 5,
              fontSize: 12, color: '#64748B', cursor: 'pointer',
            }}>
              <input
                type="checkbox" checked={showImpact}
                onChange={e => setShowImpact(e.target.checked)}
                style={{ accentColor: '#2874f0', width: 12, height: 12 }}
              />
              Show Impact
            </label>
            {changedCount > 0 && (
              <span style={{
                fontSize: 10, fontWeight: 600, padding: '2px 9px',
                borderRadius: 20, background: '#F0FDF4',
                color: '#16A34A', border: '1px solid #BBF7D0',
              }}>
                {changedCount} updated
              </span>
            )}
          </div>
        </div>

        {/* Category + Description rows */}
        <div style={{ overflowX: 'auto' }}>
          <table className="d-table">
            <thead>
              <tr>
                <th style={{ width: 32, textAlign: 'right' }}>#</th>
                <th style={{ width: 140 }}>Field</th>
                {showImpact && <th style={{ width: 95 }}>Impact</th>}
                <th>Original</th>
                <th>Current</th>
              </tr>
            </thead>
            <tbody>
              {[
                { label: 'Category',    orig: normalize(original?.category),   curr: normalize(current?.category),   impact: 'HIGH'   },
                { label: 'Description', orig: normalize(original?.description), curr: normalize(current?.description), impact: 'MEDIUM' },
              ].map(row => {
                const changed = isChanged(row.orig, row.curr)
                return (
                  <tr key={row.label} style={{
                    background: changed ? 'rgba(16,185,129,0.02)' : 'transparent',
                    borderLeft: `2px solid ${changed ? '#34D399' : 'transparent'}`,
                  }}>
                    <td style={{ padding: '7px 12px', fontSize: 10, color: '#CBD5E1', textAlign: 'right', fontFamily: 'JetBrains Mono, monospace' }}>—</td>
                    <td style={{ padding: '7px 12px', fontSize: 12, color: '#475569', fontWeight: 500 }}>{row.label}</td>
                    {showImpact && <td style={{ padding: '7px 12px' }}><ImpactCell type={row.impact}/></td>}
                    <td style={{
                      padding: '7px 12px', fontSize: 12, color: '#94A3B8',
                      textDecoration: changed ? 'line-through' : 'none',
                      wordBreak: 'break-all', maxWidth: 240,
                    }}>
                      {row.orig || '—'}
                    </td>
                    <td style={{ padding: '7px 12px', fontSize: 12, wordBreak: 'break-all', maxWidth: 240 }}>
                      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 4 }}>
                        <span style={{ color: changed ? '#059669' : '#64748B', fontWeight: changed ? 500 : 400 }}>
                          {row.curr || '—'}
                        </span>
                        {changed && <CopyBtn text={row.curr}/>}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        {/* Spec coverage + filters */}
        <SpecCoverage filled={filledCount} total={coverageTotal}/>
        <FilterTabs active={filter} onChange={setFilter} counts={counts}/>

        {/* Spec rows */}
        <div style={{ overflowX: 'auto' }}>
          <table className="d-table">
            <thead>
              <tr>
                <th style={{ width: 32, textAlign: 'right' }}>#</th>
                <th style={{ width: 160 }}>Spec</th>
                {showImpact && <th style={{ width: 95 }}>Impact</th>}
                <th>Original</th>
                <th>Optimized</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.map((r, i) => (
                <SpecRow key={r.key} idx={i + 1} field={r.key}
                  origVal={r.origVal} currVal={r.currVal} showImpact={showImpact}/>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={showImpact ? 5 : 4} style={{
                  padding: '8px 16px', fontSize: 11, color: '#94A3B8',
                  background: '#FAFBFD', borderTop: '1px solid #EEF1F7',
                }}>
                  {filteredRows.length} rows
                  {counts.new > 0 && (
                    <span style={{ marginLeft: 10, color: '#26a541', fontWeight: 600 }}>
                      {counts.new} new
                    </span>
                  )}
                  {counts.changed > 0 && (
                    <span style={{ marginLeft: 10, color: '#059669', fontWeight: 600 }}>
                      {counts.changed} updated
                    </span>
                  )}
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  )
}
