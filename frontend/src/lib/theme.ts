import { DEFAULT_THEME, type Theme } from "../types/theme";

const THEME_STORAGE_KEY = "billcheck:theme";
const VALID_THEMES: Theme[] = ["blush-pink", "sky-blue", "golden-yellow", "peach-orange"];

export function getStoredTheme(): Theme {
  const stored = localStorage.getItem(THEME_STORAGE_KEY);
  return (VALID_THEMES as string[]).includes(stored ?? "") ? (stored as Theme) : DEFAULT_THEME;
}

export function storeTheme(theme: Theme): void {
  localStorage.setItem(THEME_STORAGE_KEY, theme);
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
}
