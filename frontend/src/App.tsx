import { useEffect, useState } from "react";
import "./App.css";
import { BillBrowser } from "./components/BillBrowser";
import { LandingPage } from "./components/LandingPage";
import { ProfileForm } from "./components/ProfileForm";
import { SettingsPage } from "./components/SettingsPage";
import { applyTheme, getStoredTheme, storeTheme } from "./lib/theme";
import type { Theme } from "./types/theme";

type Tab = "landing" | "bills" | "profile" | "settings";

interface DelegationFilter {
  state: string;
  district: number;
}

function App() {
  const [tab, setTab] = useState<Tab>("landing");
  const [theme, setTheme] = useState<Theme>(() => getStoredTheme());
  const [delegationFilter, setDelegationFilter] = useState<DelegationFilter | null>(null);
  // Bumped on every "view my delegation" click so BillBrowser remounts with
  // the new filter even if the same state/district was selected before.
  const [billBrowserKey, setBillBrowserKey] = useState(0);

  useEffect(() => {
    applyTheme(theme);
    storeTheme(theme);
  }, [theme]);

  function handleViewDelegation(stateAbbr: string, district: number) {
    setDelegationFilter({ state: stateAbbr, district });
    setBillBrowserKey((k) => k + 1);
    setTab("bills");
  }

  return (
    <div className="app">
      <header className="site-header">
        <button type="button" className="site-header__logo" onClick={() => setTab("landing")}>
          Bill<span className="site-header__logo-accent">Check</span>
        </button>

        <nav className="site-header__nav" aria-label="Sections">
          <button
            type="button"
            className={`site-header__link ${tab === "landing" ? "site-header__link--active" : ""}`}
            onClick={() => setTab("landing")}
          >
            Home
          </button>
          <button
            type="button"
            className={`site-header__link ${tab === "bills" ? "site-header__link--active" : ""}`}
            onClick={() => setTab("bills")}
          >
            Browse bills
          </button>
          <button
            type="button"
            className={`site-header__link ${tab === "profile" ? "site-header__link--active" : ""}`}
            onClick={() => setTab("profile")}
          >
            My ballot
          </button>
          <button
            type="button"
            className={`site-header__link ${tab === "settings" ? "site-header__link--active" : ""}`}
            onClick={() => setTab("settings")}
          >
            Settings
          </button>
        </nav>
      </header>

      <main>
        {tab === "landing" && (
          <LandingPage
            onBrowseBills={() => setTab("bills")}
            onSetUpProfile={() => setTab("profile")}
          />
        )}
        {tab === "bills" && (
          <BillBrowser
            key={billBrowserKey}
            initialState={delegationFilter?.state}
            initialDistrict={delegationFilter?.district}
          />
        )}
        {tab === "profile" && <ProfileForm onViewDelegation={handleViewDelegation} />}
        {tab === "settings" && <SettingsPage theme={theme} onThemeChange={setTheme} />}
      </main>
    </div>
  );
}

export default App;
