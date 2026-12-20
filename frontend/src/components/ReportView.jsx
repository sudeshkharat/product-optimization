function IssueRow({ text, severity = 'medium' }) {
  const parts  = text.split(' — ')
  const issue  = parts[0]
  const impact = parts.slice(1).join(' — ')
  const colors = {
    high:   { dot: '#ff6161', issue: '#991B1B', impact: '#7F1D1D' },
    medium: { dot: '#ff9f00', issue: '#92400E', impact: '#78350F' },
    low:    { dot: '#94A3B8', issue: '#475569', impact: '#64748B' },
  }
  const c = colors[severity] || colors.medium
  return (
    <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
      <span style={{ width: 6, height: 6, borderRadius: '50%', background: c.dot, flexShrink: 0, marginTop: 5 }}/>
      <div>
        <p style={{ fontSize: 13, fontWeight: 500, color: c.issue, lineHeight: 1.5 }}>{issue}</p>
        {impact && <p style={{ fontSize: 12, color: c.impact, lineHeight: 1.55, marginTop: 2, opacity: 0.85 }}>{impact}</p>}
      </div>
    </div>
  )
}

function SectionCard({ title, icon, children }) {
  return (
    <div className="d-card" style={{ padding: '20px 22px', overflow: 'hidden' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 16 }}>
        {icon && <span style={{ color: '#94A3B8', display: 'flex', flexShrink: 0 }}>{icon}</span>}
        <span className="section-label">{title}</span>
      </div>
      {children}
    </div>
  )
}

function StatusBadge({ color = 'blue', children }) {
  const variants = {
    green:  { bg: '#F0FDF4', color: '#16A34A', border: '#BBF7D0' },
    amber:  { bg: '#FFFBEB', color: '#D97706', border: '#FDE68A' },
    red:    { bg: '#FEF2F2', color: '#DC2626', border: '#FECACA' },
    blue:   { bg: '#EFF6FF', color: '#2874f0', border: '#BFDBFE' },
    gray:   { bg: '#F8FAFC', color: '#64748B', border: '#E2E8F0' },
  }
  const v = variants[color] || variants.blue
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center',
      padding: '2px 9px', borderRadius: 6, fontSize: 11, fontWeight: 600,
      background: v.bg, color: v.color, border: `1px solid ${v.border}`,
    }}>
      {children}
    </span>
  )
}

function ScoreDelta({ before, after }) {
  if (!before || !after) return null
  const delta = Math.round(after.health_score) - Math.round(before.health_score)
  const color = delta > 0 ? '#16A34A' : delta < 0 ? '#DC2626' : '#94A3B8'
  return (
    <span style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 13, fontWeight: 700, color }}>
      {Math.round(before.health_score)}
      <span style={{ color: '#94A3B8', margin: '0 5px' }}>→</span>
      {Math.round(after.health_score)}
      <span style={{ fontSize: 11, marginLeft: 5, color }}>
        ({delta >= 0 ? '+' : ''}{delta})
      </span>
    </span>
  )
}

const Icons = {
  AlertTriangle: () => (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
      <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
    </svg>
  ),
  Tag: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z"/>
      <line x1="7" y1="7" x2="7.01" y2="7"/>
    </svg>
  ),
  Type: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="4 7 4 4 20 4 20 7"/><line x1="9" y1="20" x2="15" y2="20"/><line x1="12" y1="4" x2="12" y2="20"/>
    </svg>
  ),
  FileText: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
      <polyline points="14 2 14 8 20 8"/>
      <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
      <polyline points="10 9 9 9 8 9"/>
    </svg>
  ),
  Trash2: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6"/>
      <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
      <line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>
    </svg>
  ),
  List: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/>
      <line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>
    </svg>
  ),
  CheckCircle: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>
      <polyline points="22 4 12 14.01 9 11.01"/>
    </svg>
  ),
  History: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="1 4 1 10 7 10"/>
      <path d="M3.51 15a9 9 0 102.13-9.36L1 10"/>
    </svg>
  ),
  BarChart2: () => (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
    </svg>
  ),
}

export default function ReportView({ auditTrail, fillSummary, optimizationHistory, scoreData }) {
  const hasAudit   = !!auditTrail
  const hasFill    = !!fillSummary
  const hasHistory = optimizationHistory?.length > 0

  if (!hasAudit && !hasFill && !hasHistory && !scoreData) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '64px 0', gap: 10, textAlign: 'center' }}>
        <div style={{ width: 48, height: 48, borderRadius: 14, background: '#F1F5F9', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94A3B8' }}>
          <Icons.BarChart2/>
        </div>
        <p style={{ fontSize: 14, color: '#94A3B8', fontWeight: 500 }}>Run an optimization to see the full audit report.</p>
      </div>
    )
  }

  return (
    <div className="animate-fadeIn" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>

      {/* MPN Warning */}
      {auditTrail?.mpn && !auditTrail.mpn.found && (
        <div style={{
          display: 'flex', gap: 12, padding: '14px 16px', borderRadius: 12,
          background: '#FFFBEB', border: '1px solid #FDE68A',
        }}>
          <span style={{ color: '#D97706', flexShrink: 0, display: 'flex', marginTop: 1 }}>
            <Icons.AlertTriangle/>
          </span>
          <div>
            <p style={{ fontSize: 13, fontWeight: 600, color: '#92400E', marginBottom: 4 }}>No Valid MPN Found</p>
            <p style={{ fontSize: 12.5, color: '#78350F', lineHeight: 1.6, opacity: 0.85 }}>
              {auditTrail.mpn.warning || 'OE/OEM and Interchange part numbers may be incomplete. Spec fill relied on title keywords and brand name only.'}
            </p>
            {auditTrail.mpn.values?.length > 0 && (
              <p style={{ fontSize: 12, color: '#B45309', marginTop: 6, fontFamily: 'JetBrains Mono, monospace' }}>
                Rejected: {auditTrail.mpn.values.map(v => `"${v}"`).join(', ')}
              </p>
            )}
          </div>
        </div>
      )}

      {/* Score Analysis */}
      {scoreData?.score_report && Object.keys(scoreData.score_report).length > 0 && (
        <SectionCard title="Score Analysis" icon={<Icons.BarChart2/>}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {Object.entries(scoreData.score_report).map(([dim, reason]) => (
              <div key={dim} style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
                <span style={{
                  fontSize: 11, fontWeight: 600, color: '#94A3B8', textTransform: 'capitalize',
                  whiteSpace: 'nowrap', paddingTop: 2, minWidth: 100, letterSpacing: '0.02em',
                }}>
                  {dim.replace('_', ' ')}
                </span>
                <span style={{ fontSize: 13, color: '#334155', lineHeight: 1.6 }}>{reason}</span>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Category Correction */}
      {auditTrail?.category && (
        <SectionCard title="Category" icon={<Icons.Tag/>}>
          {auditTrail.category.corrected ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <StatusBadge color="amber">Corrected</StatusBadge>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 4 }}>
                <p style={{ fontSize: 12.5, color: '#94A3B8', textDecoration: 'line-through', fontFamily: 'JetBrains Mono, monospace' }}>
                  {auditTrail.category.original}
                </p>
                <p style={{ fontSize: 12.5, color: '#16A34A', fontFamily: 'JetBrains Mono, monospace', fontWeight: 600 }}>
                  {auditTrail.category.corrected_to}
                </p>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <StatusBadge color="green">✓ Correct</StatusBadge>
              <span style={{ fontSize: 12.5, color: '#64748B', fontFamily: 'JetBrains Mono, monospace' }}>
                {auditTrail.category.original}
              </span>
            </div>
          )}
        </SectionCard>
      )}

      {/* Title Audit */}
      {(auditTrail?.title_corrections || auditTrail?.llm_issues?.title?.length > 0) && (
        <SectionCard title="Title Audit" icon={<Icons.Type/>}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {auditTrail.title_corrections && (
              <div>
                <p className="section-label" style={{ marginBottom: 8 }}>Corrected to</p>
                <p style={{ fontSize: 13, color: '#16A34A', fontFamily: 'JetBrains Mono, monospace', lineHeight: 1.55, letterSpacing: '-0.01em' }}>
                  {auditTrail.title_corrections}
                </p>
              </div>
            )}
            {auditTrail.llm_issues?.title?.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {auditTrail.llm_issues.title.map((issue, i) => (
                  <IssueRow key={i} text={issue} severity="medium"/>
                ))}
              </div>
            )}
          </div>
        </SectionCard>
      )}

      {/* Description Audit */}
      {auditTrail?.llm_issues?.description?.length > 0 && (
        <SectionCard title="Description Audit" icon={<Icons.FileText/>}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {auditTrail.llm_issues.description.map((issue, i) => (
              <IssueRow key={i} text={issue} severity="medium"/>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Removed Specs */}
      {auditTrail?.removed_specs && Object.keys(auditTrail.removed_specs).length > 0 && (
        <SectionCard title="Removed Invalid Specs" icon={<Icons.Trash2/>}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {Object.entries(auditTrail.removed_specs).map(([k, v]) => (
              <div key={k} style={{ padding: '10px 12px', borderRadius: 8, background: '#FEF2F2', border: '1px solid #FECACA' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                  <span style={{ fontSize: 12.5, fontWeight: 600, color: '#DC2626', minWidth: 140 }}>{k}</span>
                  <span style={{ fontSize: 12, color: '#DC2626', fontFamily: 'JetBrains Mono, monospace', textDecoration: 'line-through', opacity: 0.7 }}>
                    {String(v)}
                  </span>
                </div>
                <p style={{ fontSize: 11.5, color: '#9F1239', opacity: 0.75 }}>
                  Invalid value — could mislead buyers or break fitment filters
                </p>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Item Spec Issues */}
      {(() => {
        const issues = auditTrail?.llm_issues?.item_specs?.filter(i =>
          !i.startsWith('Missing') && !i.includes('aspects filled') && !i.includes('item specifics filled')
        ) ?? []
        return issues.length > 0 ? (
          <SectionCard title="Item Spec Issues" icon={<Icons.List/>}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {issues.map((issue, i) => (
                <IssueRow key={i} text={issue} severity="medium"/>
              ))}
            </div>
          </SectionCard>
        ) : null
      })()}

      {/* Fill Summary */}
      {hasFill && (
        <SectionCard title="Spec Fill Summary" icon={<Icons.CheckCircle/>}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
            {fillSummary.newly_filled?.length > 0 && (
              <div>
                <p className="section-label" style={{ marginBottom: 10 }}>
                  Newly Filled ({fillSummary.newly_filled.length})
                </p>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                  {fillSummary.newly_filled.map(f => (
                    <div key={f.field} style={{ display: 'flex', gap: 10, alignItems: 'baseline' }}>
                      <span style={{ fontSize: 12, color: '#64748B', minWidth: 120, flexShrink: 0 }}>{f.field}</span>
                      <span style={{ fontSize: 12, color: '#16A34A', fontFamily: 'JetBrains Mono, monospace', fontWeight: 600 }}>{f.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            {fillSummary.still_missing?.length > 0 && (
              <div>
                <p className="section-label" style={{ marginBottom: 10 }}>
                  Still Missing ({fillSummary.still_missing.length})
                </p>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {fillSummary.still_missing.map(f => (
                    <div key={f} style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                      <span style={{ width: 5, height: 5, borderRadius: '50%', background: '#E2E8F0', flexShrink: 0 }}/>
                      <span style={{ fontSize: 12.5, color: '#94A3B8' }}>{f}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </SectionCard>
      )}

      {/* Optimization History */}
      {hasHistory && (
        <SectionCard title="Optimization History" icon={<Icons.History/>}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
            {optimizationHistory.map((run, i) => (
              <div key={i} style={{
                display: 'flex', alignItems: 'flex-start', gap: 14, padding: '12px 0',
                borderBottom: i < optimizationHistory.length - 1 ? '1px solid rgba(15,23,42,0.05)' : 'none',
              }}>
                <span style={{
                  fontSize: 11, fontWeight: 700, color: '#94A3B8',
                  fontFamily: 'JetBrains Mono, monospace', paddingTop: 2,
                  minWidth: 24, flexShrink: 0,
                }}>
                  #{i + 1}
                </span>
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <StatusBadge color="blue">{run.selection}</StatusBadge>
                    <ScoreDelta before={run.score_before} after={run.score_after}/>
                  </div>
                  {run.newly_filled?.length > 0 && (
                    <p style={{ fontSize: 12.5, color: '#64748B' }}>
                      +{run.newly_filled.length} spec{run.newly_filled.length > 1 ? 's' : ''} filled:{' '}
                      <span style={{ color: '#16A34A', fontWeight: 600 }}>
                        {run.newly_filled.map(f => f.field ?? f).join(', ')}
                      </span>
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

    </div>
  )
}
