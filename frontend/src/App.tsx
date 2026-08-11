import { lazy, Suspense, useState } from "react";
import "./App.css";
import { LandingPage } from "./components/LandingPage";
import { ProfileForm } from "./components/ProfileForm";
import { RepresentativesPage } from "./components/RepresentativesPage";

// MapLibre GL (~1MB) is only needed on the Maps tab or the ballot page's
// healthcare section — code-split so everyone else's initial load skips it.
const MapsPage = lazy(() => import("./components/MapsPage").then((m) => ({ default: m.MapsPage })));

// Tailwind/shadcn + Recharts are only needed on the Ballot Measures tab —
// code-split so everyone else's initial load skips them.
const BallotMeasuresPage = lazy(() =>
  import("./components/BallotMeasuresPage").then((m) => ({ default: m.BallotMeasuresPage })),
);
const BallotMeasureDetail = lazy(() =>
  import("./components/BallotMeasureDetail").then((m) => ({ default: m.BallotMeasureDetail })),
);

type Tab = "landing" | "representatives" | "maps" | "profile" | "ballot";

const NAV_ITEMS: { tab: Tab; label: string }[] = [
  { tab: "landing", label: "Home" },
  { tab: "profile", label: "My ballot" },
  { tab: "ballot", label: "Ballot Measures" },
  { tab: "representatives", label: "Representatives" },
  { tab: "maps", label: "Maps" },
];

function App() {
  const [tab, setTab] = useState<Tab>("landing");
  const [selectedMeasureId, setSelectedMeasureId] = useState<string | null>(null);

  return (
    <div className="app">
      <header className="site-header">
        <button type="button" className="site-header__logo" onClick={() => setTab("landing")}>
          billcheck<span className="site-header__logo-dot">.</span>
        </button>

        <nav className="site-header__nav" aria-label="Sections">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.tab}
              type="button"
              className={`site-header__link ${tab === item.tab ? "site-header__link--active" : ""}`}
              onClick={() => setTab(item.tab)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>

      <main>
        {tab === "landing" && <LandingPage onSetUpProfile={() => setTab("profile")} />}
        {tab === "representatives" && <RepresentativesPage />}
        {tab === "maps" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading map…</div>}>
            <MapsPage />
          </Suspense>
        )}
        {tab === "profile" && <ProfileForm />}
        {tab === "ballot" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading ballot measures…</div>}>
            {selectedMeasureId ? (
              <BallotMeasureDetail measureId={selectedMeasureId} onBack={() => setSelectedMeasureId(null)} />
            ) : (
              <BallotMeasuresPage onSelectMeasure={setSelectedMeasureId} />
            )}
          </Suspense>
        )}
      </main>
    </div>
  );
}

export default App;
