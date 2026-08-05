export type Theme = "blush-pink" | "sky-blue" | "golden-yellow" | "peach-orange";

export const DEFAULT_THEME: Theme = "blush-pink";

export const THEME_LABELS: Record<Theme, string> = {
  "golden-yellow": "Golden Yellow",
  "sky-blue": "Sky Blue",
  "peach-orange": "Peach Orange",
  "blush-pink": "Blush Pink",
};

// Swatch dot colors shown in the theme picker — kept in sync with each
// theme's --primary value in index.css.
export const THEME_SWATCH_COLORS: Record<Theme, string> = {
  "golden-yellow": "#D97706",
  "sky-blue": "#3B82F6",
  "peach-orange": "#F97316",
  "blush-pink": "#EC4899",
};

export const THEME_ORDER: Theme[] = ["golden-yellow", "sky-blue", "peach-orange", "blush-pink"];
