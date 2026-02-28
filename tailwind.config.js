/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class', // enable class-based dark theme (default is 'media')
  content: [
    "./**/*.py",
    "./templates/**/*.html",
    "./src/**/*.js",
    "./static/**/*.css",
    "./src/**/*.css",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};
