/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{vue,js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: '#4F46E5',
          50: '#EEEDFD',
          100: '#DDDCFB',
          200: '#BBB8F7',
          300: '#9995F3',
          400: '#7771EF',
          500: '#554EEB',
          600: '#4F46E5',
          700: '#2D25C9',
          800: '#221C97',
          900: '#171365',
        },
        surface: {
          DEFAULT: '#0F0F1A',
          50: '#1A1A2E',
          100: '#16213E',
          200: '#1E1E32',
          300: '#252540',
          400: '#2D2D50',
        },
        border: {
          DEFAULT: '#2D2D50',
          light: '#3D3D60',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 20px rgba(79, 70, 229, 0.3)',
        'glow-sm': '0 0 10px rgba(79, 70, 229, 0.2)',
      },
    },
  },
  plugins: [],
}
