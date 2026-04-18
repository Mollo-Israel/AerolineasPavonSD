/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Paleta Aerolíneas Pavón
        navy: {
          50:  '#EFF3FA',
          100: '#D0DCF0',
          200: '#A3BAE0',
          300: '#6B8FCB',
          400: '#3B66B5',
          500: '#1E3A5F',
          600: '#162D4A',
          700: '#0F2038',
          800: '#0A1628',
          900: '#060D1A',
        },
        gold: {
          50:  '#FDF9EC',
          100: '#F7EEC5',
          200: '#F0D080',
          300: '#E8B84D',
          400: '#C9A84C',
          500: '#A88A2A',
          600: '#856D1A',
          700: '#5E4E10',
          800: '#3D330A',
          900: '#1E1A05',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        'card': '0 2px 16px rgba(10, 22, 40, 0.12)',
        'card-hover': '0 8px 32px rgba(10, 22, 40, 0.20)',
        'premium': '0 4px 24px rgba(201, 168, 76, 0.25)',
      },
      backgroundImage: {
        'hero-gradient': 'linear-gradient(135deg, #0A1628 0%, #1E3A5F 50%, #162D4A 100%)',
        'gold-gradient': 'linear-gradient(135deg, #C9A84C 0%, #F0D080 50%, #C9A84C 100%)',
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-in-out',
        'slide-up': 'slideUp 0.4s ease-out',
        'pulse-gold': 'pulseGold 2s infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { transform: 'translateY(20px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        pulseGold: {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(201, 168, 76, 0.4)' },
          '50%': { boxShadow: '0 0 0 8px rgba(201, 168, 76, 0)' },
        },
      },
    },
  },
  plugins: [],
}
