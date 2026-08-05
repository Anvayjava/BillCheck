import { THEME_LABELS, THEME_ORDER, THEME_SWATCH_COLORS, type Theme } from "../types/theme";

interface SettingsPageProps {
  theme: Theme;
  onThemeChange: (theme: Theme) => void;
}

export function SettingsPage({ theme, onThemeChange }: SettingsPageProps) {
  return (
    <div className="settings-page">
      <div className="settings-card">
        <h2 className="settings-card__label">App theme</h2>
        <div className="theme-switcher">
          {THEME_ORDER.map((option) => (
            <button
              key={option}
              type="button"
              className={`theme-switcher__option ${option === theme ? "theme-switcher__option--active" : ""}`}
              onClick={() => onThemeChange(option)}
            >
              <span
                className="theme-switcher__dot"
                style={{ background: THEME_SWATCH_COLORS[option] }}
                aria-hidden="true"
              />
              {THEME_LABELS[option]}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
