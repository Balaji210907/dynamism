import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        raised: "var(--bg-raised)",
        subtle: "var(--border-subtle)",
        strong: "var(--border-strong)",
        primary: "var(--text-primary)",
        secondary: "var(--text-secondary)",
        tertiary: "var(--text-tertiary)",
        accent: "var(--accent)",
        "accent-subtle": "var(--accent-subtle)",
        success: "var(--success)",
        warning: "var(--warning)",
        danger: "var(--danger)",
        info: "var(--info)",
        restricted: "var(--restricted)",
        navy: "var(--navy)",
        "navy-soft": "var(--navy-soft)",
        brand: "var(--accent)",
        "brand-bright": "var(--accent-bright)",
        ink: "var(--text-primary)",
        muted: "var(--text-secondary)",
        line: "var(--border-subtle)",
        softblue: "var(--tile-blue)",
        mint: "var(--tile-green)",
        lavender: "var(--tile-lavender)",
      },
      fontFamily: {
        sans: [
          "Inter",
          "Geist Sans",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      borderRadius: {
        chip: "6px",
        control: "10px",
        card: "14px",
      },
      boxShadow: {
        popover: "0 12px 32px rgba(41, 57, 77, 0.12)",
        card: "0 1px 2px rgba(41, 57, 77, 0.03), 0 6px 18px rgba(146, 195, 242, 0.10)",
        panel: "0 1px 2px rgba(41, 57, 77, 0.03), 0 10px 30px rgba(146, 195, 242, 0.12)",
        brand: "0 8px 22px rgba(146, 195, 242, 0.35)",
      },
      maxWidth: {
        reading: "1040px",
      },
    },
  },
  plugins: [],
};

export default config;
