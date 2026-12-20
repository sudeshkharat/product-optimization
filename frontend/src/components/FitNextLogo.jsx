// RevBoost AI — crisp SVG logos (infinitely scalable, no blur at any size)

/** Circular badge logo — used in header & favicon */
export function LogoBadge({ size = 40, className = '' }) {
  return (
    <img
      src="/logo-circle.svg"
      alt="RevBoost AI"
      width={size}
      height={size}
      className={`rounded-full ${className}`}
      style={{ width: size, height: size }}
    />
  )
}

/** Rectangular / flat logo — used on landing hero */
export function LogoRect({ height = 56, className = '' }) {
  return (
    <img
      src="/logo-rect.svg"
      alt="RevBoost AI"
      className={`object-contain ${className}`}
      style={{ height }}
    />
  )
}

/** Icon alias — circular (for backward compat) */
export function LogoIcon({ size = 32, className = '' }) {
  return <LogoBadge size={size} className={className} />
}

/** Full brand header — compact=true for sticky nav, dark=true for dark backgrounds */
export default function FitNextBrand({ compact = false, dark = false }) {
  return (
    <div className="flex items-center gap-3">
      <LogoBadge size={compact ? 34 : 40} />
      <div>
        <div className="flex items-baseline gap-1">
          <span className={`font-extrabold tracking-tight italic fn-gradient-text ${compact ? 'text-lg' : 'text-xl'}`}>
            Rev
          </span>
          <span className={`font-extrabold tracking-tight ${compact ? 'text-lg' : 'text-xl'}`}
            style={{ color: dark ? '#e2e8f0' : '#0f172a' }}>
            Boost
          </span>
          <span className={`font-bold fn-gradient-text ml-1 ${compact ? 'text-base' : 'text-lg'}`}>
            AI
          </span>
        </div>
        {!compact && (
          <p className={`text-[10px] tracking-wide uppercase whitespace-nowrap ${dark ? 'text-slate-400' : 'text-fn-muted'}`}>
            Rev Your Listings · Boost Your Sales
          </p>
        )}
      </div>
    </div>
  )
}
