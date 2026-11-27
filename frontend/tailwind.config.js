/** @type {import('tailwindcss').Config} */
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        canvas: token('canvas'),
        surface: token('surface'),
        raised: token('raised'),
        ink: token('ink'),
        muted: token('muted'),
        line: token('line'),
        primary: { DEFAULT: token('primary'), ink: token('primary-ink'), soft: token('primary-soft') },
        eosin: { DEFAULT: token('eosin'), soft: token('eosin-soft') },
        viable: { DEFAULT: token('viable'), soft: token('viable-soft') },
        caution: { DEFAULT: token('caution'), soft: token('caution-soft') },
        danger: { DEFAULT: token('danger'), soft: token('danger-soft') },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        '2xs': ['11px', '16px'],
        xs: ['12px', '17px'],
        sm: ['13.5px', '20px'],
        base: ['15px', '23px'],
        lg: ['17px', '25px'],
        xl: ['20px', '28px'],
        '2xl': ['25px', '32px'],
        '3xl': ['32px', '38px'],
      },
      borderRadius: {
        sm: '4px',
        DEFAULT: '6px',
        md: '8px',
        lg: '10px',
        xl: '14px',
      },
      boxShadow: {
        pop: '0 12px 32px -8px rgb(14 26 43 / 0.22), 0 2px 6px rgb(14 26 43 / 0.08)',
      },
      keyframes: {
        'fade-in': { from: { opacity: '0' }, to: { opacity: '1' } },
        'panel-in': { from: { transform: 'translateX(16px)', opacity: '0' }, to: { transform: 'none', opacity: '1' } },
        'menu-in': { from: { transform: 'translateY(-4px)', opacity: '0' }, to: { transform: 'none', opacity: '1' } },
      },
      animation: {
        'fade-in': 'fade-in 160ms ease-out',
        'panel-in': 'panel-in 200ms cubic-bezier(.2,.8,.2,1)',
        'menu-in': 'menu-in 140ms ease-out',
      },
    },
  },
  plugins: [],
};
