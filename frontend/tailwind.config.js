/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans Thai"', '"Noto Sans Thai"', 'Sarabun', '"Segoe UI"', 'sans-serif'],
        mono: ['"JetBrains Mono"', '"Cascadia Mono"', 'Consolas', 'monospace'],
      },
      colors: {
        cockpit: {
          bg: '#090d16',
          panel: '#0f1623',
          card: '#141d2e',
          border: '#1e293b',
          hover: '#1b263b',
          accent: '#38bdf8',
          neonRed: '#ff3b5c',
          gold: '#facc15',
          amber: '#f59e0b',
        },
      },
    },
  },
  plugins: [],
};
