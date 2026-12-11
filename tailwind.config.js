/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Safety-fleet palette: deep slate neutrals + teal primary, amber/red for severity.
        brand: {
          50: '#effcf9',
          100: '#d5f5ee',
          200: '#aeeade',
          300: '#77d8c9',
          400: '#3fbcaf',
          500: '#1ba296',
          600: '#128278',
          700: '#116861',
          800: '#125350',
          900: '#134543',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
