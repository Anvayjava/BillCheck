import { lazy, Suspense, useState } from "react";
import "./App.css";
import { LandingPage } from "./components/LandingPage";
import { NavHeader, type CandidTab } from "./components/NavHeader";
import { ProfileForm } from "./components/ProfileForm";
import { RepresentativesPage } from "./components/RepresentativesPage";
import { getStoredProfileId } from "./api/userProfile";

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

// framer-motion + recharts + swr are only needed on these three tabs —
// code-split so everyone else's initial load skips them.
const BudgetVisualizer = lazy(() =>
  import("./components/BudgetVisualizer").then((m) => ({ default: m.BudgetVisualizer })),
);
const RacesPage = lazy(() => import("./components/RacesPage").then((m) => ({ default: m.RacesPage })));
const ImpactSimulator = lazy(() =>
  import("./components/ImpactSimulator").then((m) => ({ default: m.ImpactSimulator })),
);

type Tab = CandidTab;

function App() {
  const [tab, setTab] = useState<Tab>("landing");
  const [selectedMeasureId, setSelectedMeasureId] = useState<string | null>(null);
  const [hasStoredProfile] = useState<boolean>(() => getStoredProfileId() !== null);

  return (
    <div className="app">
      <NavHeader
        activeTab={tab}
        onNavigate={setTab}
        zipCode={hasStoredProfile ? "•••••" : null}
        onChangeProfile={() => setTab("profile")}
      />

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
        {tab === "spending" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading spending data…</div>}>
            <BudgetVisualizer />
          </Suspense>
        )}
        {tab === "races" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading races…</div>}>
            <RacesPage onNeedProfile={() => setTab("profile")} />
          </Suspense>
        )}
        {tab === "simulate" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading simulator…</div>}>
            <ImpactSimulator />
          </Suspense>
        )}
      </main>
    </div>
  );
}

export default App;
