/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f3f6fb',
          100: '#e4ebf5',
          200: '#c7d6e9',
          300: '#9ab5d6',
          400: '#668cbd',
          500: '#456da4',
          600: '#345588',
          700: '#2a446e',
          800: '#1c3054',
          900: '#0c1f3d',
          950: '#07152b',
        },
        mint: {
          50: '#eefbf3',
          100: '#d6f5e2',
          500: '#1f9d63',
          600: '#14804f',
          700: '#106541',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          'ui-sans-serif',
          'system-ui',
          '-apple-system',
          'Segoe UI',
          'Roboto',
          'Helvetica Neue',
          'Arial',
          'sans-serif',
        ],
      },
      boxShadow: {
        card: '0 1px 2px rgba(12, 31, 61, 0.04), 0 12px 32px -12px rgba(12, 31, 61, 0.18)',
      },
    },
  },
  plugins: [],
}
