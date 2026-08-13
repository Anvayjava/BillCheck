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

// framer-motion is only needed on the Ballot Measures tab — code-split so
// everyone else's initial load skips it.
const BallotPage = lazy(() => import("./components/BallotPage").then((m) => ({ default: m.BallotPage })));
const MeasurePage = lazy(() => import("./components/MeasurePage").then((m) => ({ default: m.MeasurePage })));

// framer-motion + recharts + swr are only needed on these tabs —
// code-split so everyone else's initial load skips them.
const RacesPage = lazy(() => import("./components/RacesPage").then((m) => ({ default: m.RacesPage })));
const ImpactSimulator = lazy(() =>
  import("./components/ImpactSimulator").then((m) => ({ default: m.ImpactSimulator })),
);

type Tab = CandidTab;

function App() {
  const [tab, setTab] = useState<Tab>("landing");
  const [selectedMeasureId, setSelectedMeasureId] = useState<string | null>(null);
  const [measureReturnTab, setMeasureReturnTab] = useState<Tab>("ballot");
  const [compareZip, setCompareZip] = useState<string | null>(null);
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
        {tab === "landing" && (
          <LandingPage onSetUpProfile={() => setTab(hasStoredProfile ? "ballot" : "profile")} />
        )}
        {tab === "representatives" && <RepresentativesPage onNeedProfile={() => setTab("profile")} />}
        {tab === "maps" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading map…</div>}>
            <MapsPage
              onNeedProfile={() => setTab("profile")}
              onViewMeasure={(m) => {
                setMeasureReturnTab("maps");
                setSelectedMeasureId(m.measureId);
                setTab("ballot");
              }}
            />
          </Suspense>
        )}
        {tab === "profile" && <ProfileForm onComplete={() => setTab("ballot")} />}
        {tab === "ballot" && (
          <Suspense fallback={<div className="bill-browser__panel">Loading ballot measures…</div>}>
            {selectedMeasureId ? (
              <MeasurePage
                measureId={selectedMeasureId}
                backLabel={measureReturnTab === "maps" ? "Back to map" : "Back to ballot"}
                onBack={() => {
                  setSelectedMeasureId(null);
                  setTab(measureReturnTab);
                }}
              />
            ) : (
              <BallotPage
                onNeedProfile={() => setTab("profile")}
                onViewFull={(m) => {
                  setMeasureReturnTab("ballot");
                  setSelectedMeasureId(m.measureId);
                }}
                compareZip={compareZip}
                onCompareZipChange={setCompareZip}
              />
            )}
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
