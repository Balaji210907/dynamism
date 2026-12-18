"use client";

import { MoonIcon, SunIcon } from "./icons";
import { useTheme } from "./theme-provider";

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const { theme, toggleTheme } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      className="flex h-10 w-10 items-center justify-center rounded-full text-secondary transition-colors hover:bg-[var(--accent-subtle)] hover:text-primary"
      onClick={toggleTheme}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
      {compact ? null : <span className="hidden sm:inline">{theme === "dark" ? "Light" : "Dark"}</span>}
    </button>
  );
}
