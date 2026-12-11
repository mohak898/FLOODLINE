/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#0B1220',
        surface: '#111A2E',
        border: '#1F2A44',
        text: '#E6EBF5',
        muted: '#8A97B5',
      },
    },
  },
  plugins: [],
}
