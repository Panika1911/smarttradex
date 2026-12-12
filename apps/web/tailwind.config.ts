import type { Config } from "tailwindcss";

// Colours come from CSS variables (design tokens in app/globals.css) so dark/light themes switch without hard-coding.
const v = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"), panel: v("panel"), panel2: v("panel2"), line: v("line"),
        fg: v("fg"), muted: v("muted"), accent: v("accent"), accent2: v("accent2"),
        up: v("up"), down: v("down"), warn: v("warn"),
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      borderRadius: { xl: "14px" },
    },
  },
  plugins: [],
} satisfies Config;
