import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./features/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#102D27",
        "ink-soft": "#1C4239",
        lime: "#C9F45D",
        mist: "#F2F5F3",
        surface: "#FFFFFF",
        cobalt: "#3267E3",
        muted: "#52665C",
        line: "#DCE5DF",
        ok: "#287C5C",
        warn: "#8A5909",
        danger: "#A13C38",
      },
      fontFamily: {
        display: ["var(--font-manrope)", "Inter", "system-ui", "sans-serif"],
        body: ["var(--font-inter)", "system-ui", "sans-serif"],
        assamese: ["var(--font-noto-bengali)", "Inter", "sans-serif"],
        tabular: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
      fontVariantNumeric: { tabular: "tabular-nums" },
    },
  },
  plugins: [],
};
export default config;
