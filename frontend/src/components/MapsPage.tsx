// Ported from Candid's frontend/app/map/page.tsx (Next.js) to Vite/React.
// Adaptations: dynamic(ssr:false) removed (Vite has no SSR to opt out of),
// the profile-redirect effect replaced with an onNeedProfile callback prop,
// and router.push('/ballot/:id') replaced with an onViewMeasure callback
// (billcheck uses tab-state, not client-side routing).

import { useState } from "react";
import CityMap from "./CityMap";
import { MapInfoCard } from "./MapInfoCard";
import { useCandidProfile } from "../hooks/useCandidProfile";
import type { MapPin } from "../types/mapPin";

// One measure per category — CityMap will find a real nearby POI for each.
// IDs match the SAMPLE_MEASURES fallback in backend/app/api/ballot.py.
const CATEGORY_MEASURE_MAP: Record<string, string> = {
  education:      "hr-edu-2025",
  housing:        "hr-housing-2025",
  transportation: "hr-transit-2025",
  public_safety:  "hr-safety-2025",
  environment:    "hr-env-2025",
  healthcare:     "hr-health-2025",
  economy:        "hr-jobs-2025",
};

interface MapsPageProps {
  onNeedProfile: () => void;
  onViewMeasure: (measure: { measureId: string; title: string }) => void;
}

export function MapsPage({ onNeedProfile, onViewMeasure }: MapsPageProps) {
  const { profile, isLoading: profileLoading } = useCandidProfile();
  const [selectedPin, setSelectedPin] = useState<MapPin | null>(null);

  if (!profileLoading && profile === null) {
    onNeedProfile();
  }

  function handleViewMeasure(measureId: string, title: string) {
    onViewMeasure({ measureId, title });
  }

  return (
    <div className="relative w-full" style={{ height: "calc(100vh - 44px - 56px)" }}>
      {/* Map — CityMap renders its own category switcher internally */}
      {profile?.zip_code && (
        <CityMap
          initialZip={profile.zip_code}
          measureMap={CATEGORY_MEASURE_MAP}
          onPinClick={setSelectedPin}
          onClearPin={() => setSelectedPin(null)}
          selectedMeasureId={selectedPin?.measure_id ?? null}
        />
      )}

      {/* Bottom info card — slides up on pin click */}
      <MapInfoCard pin={selectedPin} onClose={() => setSelectedPin(null)} onViewMeasure={handleViewMeasure} />
    </div>
  );
}
