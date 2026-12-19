/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#101a18",
        paper: "#f4f6f2",
        pitch: "#1d332d",
        lime: "#c8f169"
      }
    }
  },
  plugins: []
};
