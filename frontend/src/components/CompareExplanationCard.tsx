import { useCandidExplanation } from "../hooks/useCandidExplanation";
import type { UserProfile } from "../types/userProfile";

interface CompareExplanationCardProps {
  measureId: string;
  zip: string;
  label: string;
  profile: UserProfile | null;
}

function formatImpact(dollars: number): string {
  const safe = isFinite(+dollars) ? +dollars : 0;
  const abs = Math.abs(safe);
  const sign = safe >= 0 ? "+" : "−";
  if (abs >= 1000) return `${sign}$${(abs / 1000).toFixed(1)}k`;
  return `${sign}$${abs.toFixed(0)}`;
}

export function CompareExplanationCard({ measureId, zip, label, profile }: CompareExplanationCardProps) {
  const { data, isLoading, error } = useCandidExplanation(measureId, profile, zip);

  return (
    <div
      className="flex-1 min-w-0 bg-white rounded-2xl p-5"
      style={{ boxShadow: "0 12px 40px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" }}
    >
      <p className="text-[9px] font-bold tracking-[0.2em] uppercase text-slate-300 mb-3">
        {label} · {zip}
      </p>

      {isLoading && <p className="text-sm text-slate-400">Loading…</p>}

      {!isLoading && !data && (
        <p className="text-sm text-rose-500">{error?.message ?? "Could not load explanation."}</p>
      )}

      {data && (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-slate-600 leading-relaxed">{data.plain_english_summary}</p>

          {data.personal_impact_statement && (
            <div className="bg-slate-50 rounded-xl p-4">
              <p className="text-[9px] font-bold tracking-[0.1em] uppercase text-slate-400 mb-1.5">
                What this means for you
              </p>
              <p className="text-sm text-slate-700 leading-relaxed">{data.personal_impact_statement}</p>
            </div>
          )}

          {data.budget_shifts && data.budget_shifts.length > 0 && (
            <div className="flex flex-col gap-1.5">
              {data.budget_shifts.map((s) => (
                <div key={s.category} className="flex items-center justify-between text-xs">
                  <span className="text-slate-500 capitalize">{s.category.replace(/_/g, " ")}</span>
                  <span
                    className={`font-bold font-mono ${s.personal_annual_usd >= 0 ? "text-emerald-600" : "text-rose-600"}`}
                  >
                    {formatImpact(s.personal_annual_usd)}/yr
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
