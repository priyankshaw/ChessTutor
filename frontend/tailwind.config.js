/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        chess: {
          dark: '#1e1e1e',
          darker: '#161512',
          light: '#262421',
          accent: '#81b64c',
          boardLight: '#eeeed2',
          boardDark: '#769656',
          brilliant: '#1baca6',
          great: '#5c8bb0',
          best: '#81b64c',
          book: '#d5a47e',
          good: '#96bc4b',
          inaccuracy: '#f0c15c',
          mistake: '#e58f2a',
          miss: '#ee6655',
          blunder: '#ca3431'
        }
      }
    },
  },
  plugins: [],
}
