import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#f6f8f6",
        surface: "#ffffff",
        line: "#dde4df",
        botanical: {
          950: "#07110d",
          900: "#0b1a14",
          800: "#112820",
          700: "#18392e",
        },
        forest: {
          DEFAULT: "#0f5132",
          dark: "#0a3622",
          soft: "#e8f3ee",
        },
        tealbrand: {
          DEFAULT: "#0f766e",
          soft: "#e6f4f1",
        },
        signal: {
          emerald: "#34d399",
          amber: "#f59e0b",
          coral: "#ef4444",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      keyframes: {
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        pulseSoft: {
          "0%, 100%": { opacity: "0.7" },
          "50%": { opacity: "1" },
        },
      },
      animation: {
        "fade-up": "fadeUp 0.55s cubic-bezier(0.22, 1, 0.36, 1) both",
        "pulse-soft": "pulseSoft 3s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
