/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#080d1a",
        panel: "#0d1425",
        line: "#1b263b",
        muted: "#8793aa",
        accent: "#818cf8"
      },
      fontFamily: {
        sans: ["Segoe UI", "ui-sans-serif", "system-ui", "sans-serif"]
      },
      boxShadow: {
        glow: "0 0 50px rgba(99, 102, 241, 0.12)"
      }
    }
  },
  plugins: []
};
