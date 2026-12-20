/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        d: {
          /* ── Light surfaces ── */
          bg:      '#F5F7FB',   // page background
          card:    '#FFFFFF',   // card surface
          card2:   '#EEF2F7',   // secondary / hover surface
          card3:   '#E8EDF5',   // tertiary
          /* ── Dark analytics panels ── */
          dark:    '#0F172A',   // deep slate — score rings, sidebar
          dark2:   '#1E293B',   // elevated dark
          dark3:   '#334155',   // dark border / highlight
          /* ── Brand ── */
          blue:    '#2563EB',   // primary CTA
          blue2:   '#3B82F6',   // hover / icon blue
          cyan:    '#0EA5E9',   // accent / status
          /* ── Semantic ── */
          green:   '#16A34A',   // success (readable on white)
          greenL:  '#22C55E',   // on dark panels
          orange:  '#D97706',   // warning (readable on white)
          orangeL: '#F59E0B',   // on dark panels
          red:     '#DC2626',   // error (readable on white)
          redL:    '#EF4444',   // on dark panels
          purple:  '#7C3AED',   // AI / assistant
          /* ── Text ramp ── */
          text:    '#0F172A',   // primary
          sub:     '#334155',   // secondary
          muted:   '#64748B',   // muted
          dim:     '#94A3B8',   // dimmer
          ghost:   '#CBD5E1',   // placeholder
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'Menlo', 'monospace'],
      },
      boxShadow: {
        'xs':         '0 1px 2px rgba(15,23,42,0.05)',
        'sm':         '0 1px 3px rgba(15,23,42,0.08), 0 1px 2px rgba(15,23,42,0.05)',
        'card':       '0 1px 4px rgba(15,23,42,0.06), 0 1px 2px rgba(15,23,42,0.04)',
        'card-hover': '0 4px 16px rgba(15,23,42,0.1), 0 1px 4px rgba(15,23,42,0.06)',
        'panel':      '0 4px 24px rgba(15,23,42,0.12)',
        'blue':       '0 0 0 3px rgba(37,99,235,0.16)',
        'inset-top':  'inset 0 1px 0 rgba(255,255,255,0.06)',
      },
      animation: {
        'fadeIn':    'fadeIn 0.22s ease-out both',
        'slideUp':   'slideUp 0.3s ease-out both',
        'bar-grow':  'barGrow 0.7s cubic-bezier(0.4,0,0.2,1) both',
        'pulse-dot': 'pulseDot 1.4s ease-in-out infinite',
        'float':     'floatUp 3.5s ease-in-out infinite',
        'spin':      'spin 0.75s linear infinite',
        'shimmer':   'shimmer 2s linear infinite',
        'scan':      'scanLine 8s ease-in-out infinite',
      },
      keyframes: {
        fadeIn:   { from: { opacity: 0, transform: 'translateY(5px)'  }, to: { opacity: 1, transform: 'none' } },
        slideUp:  { from: { opacity: 0, transform: 'translateY(14px)' }, to: { opacity: 1, transform: 'none' } },
        barGrow:  { from: { transform: 'scaleX(0)', transformOrigin: 'left' }, to: { transform: 'scaleX(1)', transformOrigin: 'left' } },
        pulseDot: { '0%,100%': { opacity: 1 }, '50%': { opacity: 0.25 } },
        floatUp:  { '0%,100%': { transform: 'translateY(0)', opacity: 0.7 }, '50%': { transform: 'translateY(-8px)', opacity: 1 } },
        shimmer:  { from: { backgroundPosition: '-200% center' }, to: { backgroundPosition: '200% center' } },
        scanLine: {
          '0%':  { transform: 'translateY(-20px)', opacity: 0 },
          '5%':  { opacity: 0.45 },
          '95%': { opacity: 0.45 },
          '100%':{ transform: 'translateY(100%)', opacity: 0 },
        },
      },
    },
  },
  plugins: [],
}
