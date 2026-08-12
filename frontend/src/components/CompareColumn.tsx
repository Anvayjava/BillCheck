import { useCandidMeasures } from "../hooks/useCandidMeasures";
import { useRepresentativesByZip } from "../hooks/useRepresentativesByZip";
import { MeasureCard } from "./MeasureCard";
import { LegislatorCard } from "./RepresentativesPage";
import { stateDisplayName, zipToStateAbbr } from "../lib/candidUtils";

interface CompareColumnProps {
  zip: string;
  label: string;
  housingStatus?: string;
  incomeBracket?: string;
  selectedMeasureId: string | null;
  onSelectMeasure: (measureId: string, title: string) => void;
}

function toAbs(v: number): number {
  return isFinite(+v) ? Math.abs(+v) : 0;
}

export function CompareColumn({
  zip,
  label,
  housingStatus,
  incomeBracket,
  selectedMeasureId,
  onSelectMeasure,
}: CompareColumnProps) {
  const { measures, isLoading: measuresLoading } = useCandidMeasures(zip, { housingStatus, incomeBracket });
  const { legislators, isLoading: repsLoading } = useRepresentativesByZip(zip);

  const sorted = [...measures].sort((a, b) => toAbs(b.personal_annual_usd) - toAbs(a.personal_annual_usd));
  const maxImpact = sorted.length ? toAbs(sorted[0].personal_annual_usd) : 1;

  const senators = legislators.filter((l) => l.chamber === "sen");
  const reps = legislators.filter((l) => l.chamber === "rep");

  const stateName = stateDisplayName(zipToStateAbbr(zip));

  return (
    <div className="flex-1 min-w-0 flex flex-col gap-4">
      <div
        className="bg-white rounded-3xl overflow-hidden"
        style={{ boxShadow: "0 12px 40px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" }}
      >
        <div className="px-6 pt-6 pb-4 text-center border-b border-slate-100">
          <p className="text-[9px] font-bold tracking-[0.2em] text-slate-300 uppercase mb-1.5">{label}</p>
          <h3 className="text-lg font-bold text-slate-800" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
            {stateName}
          </h3>
          <p className="text-[11px] text-slate-400 mt-1">ZIP {zip}</p>
        </div>

        <div className="divide-y divide-slate-50">
          {measuresLoading ? (
            <p className="p-6 text-sm text-slate-400">Loading measures…</p>
          ) : sorted.length === 0 ? (
            <p className="p-6 text-sm text-slate-400">No measures found.</p>
          ) : (
            sorted.map((m, i) => (
              <MeasureCard
                key={m.measure_id}
                index={i}
                maxImpact={maxImpact}
                selected={selectedMeasureId === m.measure_id}
                measureId={m.measure_id}
                title={m.title}
                summary={m.summary}
                category={m.category}
                estimatedImpact={m.personal_annual_usd}
                onSelect={() => onSelectMeasure(m.measure_id, m.title)}
              />
            ))
          )}
        </div>
      </div>

      <div
        className="bg-white rounded-3xl overflow-hidden p-6"
        style={{ boxShadow: "0 12px 40px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" }}
      >
        <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-slate-300 mb-4">Representatives</p>
        {repsLoading ? (
          <p className="text-sm text-slate-400">Loading representatives…</p>
        ) : senators.length === 0 && reps.length === 0 ? (
          <p className="text-sm text-slate-400">No representative data found for this ZIP.</p>
        ) : (
          <div className="flex flex-col gap-4">
            {senators.map((s, i) => (
              <LegislatorCard key={s.name} legislator={s} delay={i * 0.05} />
            ))}
            {reps.map((r, i) => (
              <LegislatorCard key={r.name} legislator={r} delay={i * 0.05} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
