import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, ArrowUpRight, Scale } from "lucide-react";
import { useCandidProfile } from "../hooks/useCandidProfile";
import { useCandidMeasures } from "../hooks/useCandidMeasures";
import { MeasureCard } from "./MeasureCard";
import { CompareColumn } from "./CompareColumn";
import { CompareExplanationCard } from "./CompareExplanationCard";
import { getCategoryColor, prettifyTitle, zipToStateAbbr, stateDisplayName } from "../lib/candidUtils";
import type { Measure } from "../types/ballot";

function badgeLabel(impact: number): string {
  const n = Math.round(Math.abs(impact));
  if (n === 0) return "Free";
  if (n >= 1000) return `$${(n / 1000).toFixed(1)}k/yr`;
  return `$${n.toLocaleString()}/yr`;
}

const EASE = [0.22, 1, 0.36, 1] as const;

function BallotHeader({ zip }: { zip?: string }) {
  const stateName = zip ? stateDisplayName(zipToStateAbbr(zip)) : "Your State";
  return (
    <div className="px-8 pt-8 pb-6 text-center border-b border-slate-100">
      <p className="text-[9px] font-bold tracking-[0.3em] text-slate-300 uppercase mb-1.5">OFFICIAL BALLOT — GENERAL ELECTION</p>
      <h2 className="text-xl font-bold text-slate-800 mb-1" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
        {stateName}
      </h2>
      {zip && <p className="text-[11px] text-slate-400 mb-4 tracking-wide">ZIP Code {zip} · Personalized Results</p>}

      <div className="inline-flex items-center gap-2.5 border border-slate-200 rounded-full px-4 py-1.5">
        <span className="text-[10px] font-semibold text-slate-400 tracking-wider uppercase">To vote, fill in the oval</span>
        <svg width="22" height="14" viewBox="0 0 22 14">
          <ellipse cx="11" cy="7" rx="10" ry="6" fill="#475569" />
          <ellipse cx="11" cy="7" rx="5.5" ry="3" fill="white" opacity={0.25} />
        </svg>
        <span className="text-[10px] font-semibold text-slate-400 tracking-wider uppercase">completely</span>
      </div>
    </div>
  );
}

function AnnotationPanel({ measure, onClose, onViewFull }: { measure: Measure; onClose: () => void; onViewFull: () => void }) {
  const color = getCategoryColor(measure.category);
  const safeImpact = isFinite(+measure.personal_annual_usd) ? +measure.personal_annual_usd : 0;
  const isSavings = safeImpact < 0;
  const isZero = Math.round(Math.abs(safeImpact)) === 0;

  return (
    <motion.div
      key={measure.measure_id}
      initial={{ opacity: 0, x: 32, scale: 0.98 }}
      animate={{ opacity: 1, x: 0, scale: 1 }}
      exit={{ opacity: 0, x: 32, scale: 0.98 }}
      transition={{ duration: 0.35, ease: EASE }}
      className="bg-white rounded-3xl overflow-hidden"
      style={{ boxShadow: "0 20px 60px rgba(0,0,0,0.10), 0 4px 16px rgba(0,0,0,0.05)" }}
    >
      <div className="h-1.5" style={{ background: color }} />

      <div className="px-6 pt-5 pb-0 flex items-start justify-between gap-3">
        <span className="text-[10px] font-bold tracking-[0.15em] uppercase" style={{ color }}>
          {measure.category.replace(/_/g, " ")}
        </span>
        <button
          type="button"
          onClick={onClose}
          className="text-slate-300 hover:text-slate-500 transition-colors focus:outline-none -mt-0.5 flex-shrink-0"
          aria-label="Close panel"
        >
          <X size={15} />
        </button>
      </div>

      <div className="px-6 pt-3 pb-4">
        <h2 className="text-[15px] font-bold text-slate-900 leading-snug" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
          {prettifyTitle(measure.title, measure.measure_id)}
        </h2>
      </div>

      <div className="px-6 pb-4">
        <span
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-bold ${
            isZero ? "bg-slate-100 text-slate-500" : isSavings ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
          }`}
        >
          {!isZero && (isSavings ? "▼" : "▲")}
          <span className="font-mono">{badgeLabel(safeImpact)}</span>
          {!isZero && <span className="font-normal text-[10px] opacity-60">estimated</span>}
        </span>
      </div>

      <div className="mx-6 border-t border-slate-100" />

      <div className="px-6 py-5">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-[3px] h-3.5 rounded-full" style={{ background: color }} />
          <p className="text-[9px] font-bold tracking-[0.15em] uppercase text-slate-400">What this means for you</p>
        </div>
        <p className="text-sm text-slate-600 leading-relaxed">
          {measure.summary || 'Select "View Full Analysis" for a detailed plain-English breakdown of this measure.'}
        </p>
      </div>

      <div className="px-6 pb-6">
        <motion.button
          type="button"
          onClick={onViewFull}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.97 }}
          className="w-full py-3 rounded-2xl text-sm font-semibold text-white flex items-center justify-center gap-2"
          style={{ background: color }}
        >
          View Full Analysis
          <ArrowUpRight size={15} />
        </motion.button>
      </div>
    </motion.div>
  );
}

function SkeletonRow({ index }: { index: number }) {
  return (
    <div className="flex items-start gap-4 px-6 py-5 animate-pulse" style={{ animationDelay: `${index * 0.07}s` }}>
      <div className="w-[26px] h-[16px] rounded-full bg-slate-100 mt-0.5 flex-shrink-0" />
      <div className="flex-1">
        <div className="flex items-center justify-between gap-2 mb-2">
          <div className="h-4 w-24 bg-slate-100 rounded-full" />
          <div className="h-4 w-14 bg-slate-100 rounded-full" />
        </div>
        <div className="h-3.5 w-4/5 bg-slate-100 rounded mb-1.5" />
        <div className="h-3 w-1/2 bg-slate-50 rounded mb-3" />
        <div className="h-0.5 w-full bg-slate-100 rounded-full" />
      </div>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-16 gap-3 text-center">
      <span className="text-4xl">🗳️</span>
      <p className="text-slate-500 font-medium text-sm">No measures found</p>
      <p className="text-slate-400 text-xs">Make sure the backend is running on port 8000</p>
    </div>
  );
}

function CompareToggle({
  compareZip,
  onCompareZipChange,
}: {
  compareZip: string | null;
  onCompareZipChange: (zip: string | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [error, setError] = useState<string | null>(null);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!/^\d{5}$/.test(input)) {
      setError("Enter a valid 5-digit ZIP code.");
      return;
    }
    setError(null);
    onCompareZipChange(input);
    setOpen(false);
  }

  if (compareZip) {
    return (
      <button
        type="button"
        onClick={() => onCompareZipChange(null)}
        className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-slate-800 transition-colors"
      >
        <X size={12} /> Exit comparison
      </button>
    );
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-slate-800 transition-colors"
      >
        <Scale size={12} /> Compare with another ZIP
      </button>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="inline-flex items-center gap-2">
      <input
        type="text"
        inputMode="numeric"
        pattern="\d{5}"
        maxLength={5}
        placeholder="94105"
        autoFocus
        value={input}
        onChange={(e) => setInput(e.target.value)}
        className="border border-slate-200 rounded-full px-3 py-1 text-xs w-24 focus:outline-none focus:ring-2 focus:ring-blue-200"
      />
      <button type="submit" className="px-3 py-1 rounded-full text-xs font-semibold bg-zinc-900 text-white hover:bg-zinc-800 transition-colors">
        Compare
      </button>
      {error && <span className="text-[11px] text-rose-500">{error}</span>}
    </form>
  );
}

interface BallotPageProps {
  onNeedProfile: () => void;
  onViewFull: (measure: { measureId: string; title: string; text: string }) => void;
  compareZip: string | null;
  onCompareZipChange: (zip: string | null) => void;
}

export function BallotPage({ onNeedProfile, onViewFull, compareZip, onCompareZipChange }: BallotPageProps) {
  const { profile, isLoading: profileLoading } = useCandidProfile();
  const { measures, isLoading } = useCandidMeasures(profile?.zip_code ?? null, {
    housingStatus: profile?.housing_status,
    incomeBracket: profile?.household_income_bracket,
  });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedCompareMeasure, setSelectedCompareMeasure] = useState<{ id: string; title: string } | null>(null);

  useEffect(() => {
    setSelectedCompareMeasure(null);
  }, [compareZip]);

  if (!profileLoading && profile === null) {
    onNeedProfile();
  }

  const toAbs = (v: number) => (isFinite(+v) ? Math.abs(+v) : 0);
  const sorted = (Array.isArray(measures) ? [...measures] : []).sort(
    (a, b) => toAbs(b.personal_annual_usd) - toAbs(a.personal_annual_usd),
  );
  const maxImpact = sorted.length ? toAbs(sorted[0].personal_annual_usd) : 1;
  const selected = selectedId ? (sorted.find((m) => m.measure_id === selectedId) ?? null) : null;

  function handleSelect(id: string) {
    setSelectedId((prev) => (prev === id ? null : id));
  }

  function handleViewFull(m: Measure) {
    onViewFull({ measureId: m.measure_id, title: m.title, text: m.summary });
  }

  return (
    <div className="min-h-screen bg-[#F8FAFC] -mx-10 px-10 py-8">
      <div className={compareZip ? "max-w-6xl mx-auto" : "max-w-5xl mx-auto"}>
        <div className="mb-6 flex items-center justify-between gap-4 flex-wrap">
          <span className="text-[10px] font-bold tracking-[0.2em] uppercase text-slate-400">Your personalized ballot</span>
          {profile?.zip_code && <CompareToggle compareZip={compareZip} onCompareZipChange={onCompareZipChange} />}
        </div>

        {compareZip && profile?.zip_code ? (
          <div className="flex flex-col gap-6">
            <div className="flex flex-col lg:flex-row gap-6 items-start">
              <CompareColumn
                zip={profile.zip_code}
                label="Your ZIP"
                housingStatus={profile.housing_status}
                incomeBracket={profile.household_income_bracket}
                selectedMeasureId={selectedCompareMeasure?.id ?? null}
                onSelectMeasure={(id, title) => setSelectedCompareMeasure({ id, title })}
              />
              <CompareColumn
                zip={compareZip}
                label="Comparison ZIP"
                housingStatus={profile.housing_status}
                incomeBracket={profile.household_income_bracket}
                selectedMeasureId={selectedCompareMeasure?.id ?? null}
                onSelectMeasure={(id, title) => setSelectedCompareMeasure({ id, title })}
              />
            </div>

            {selectedCompareMeasure && (
              <div className="bg-white rounded-3xl p-6" style={{ boxShadow: "0 12px 40px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" }}>
                <div className="flex items-start justify-between gap-4 mb-4">
                  <h3 className="text-base font-bold text-slate-900" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
                    {prettifyTitle(selectedCompareMeasure.title, selectedCompareMeasure.id)}
                  </h3>
                  <button
                    type="button"
                    onClick={() => setSelectedCompareMeasure(null)}
                    className="text-slate-300 hover:text-slate-500 transition-colors flex-shrink-0"
                    aria-label="Close comparison detail"
                  >
                    <X size={16} />
                  </button>
                </div>
                <div className="flex flex-col lg:flex-row gap-4 items-start">
                  <CompareExplanationCard
                    measureId={selectedCompareMeasure.id}
                    zip={profile.zip_code}
                    label="Your ZIP"
                    profile={profile}
                  />
                  <CompareExplanationCard
                    measureId={selectedCompareMeasure.id}
                    zip={compareZip}
                    label="Comparison ZIP"
                    profile={profile}
                  />
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="flex flex-col lg:flex-row gap-6 items-start">
            <motion.div
              layout
              transition={{ duration: 0.4, ease: EASE }}
              className="w-full lg:flex-1 bg-white rounded-3xl overflow-hidden"
              style={{ boxShadow: "0 12px 40px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.03)" }}
            >
              <BallotHeader zip={profile?.zip_code} />

              <div className="divide-y divide-slate-50">
                {isLoading
                  ? Array.from({ length: 4 }).map((_, i) => <SkeletonRow key={i} index={i} />)
                  : sorted.length === 0
                    ? <EmptyState />
                    : sorted.map((m, i) => (
                        <MeasureCard
                          key={m.measure_id}
                          index={i}
                          maxImpact={maxImpact}
                          selected={selectedId === m.measure_id}
                          onSelect={() => handleSelect(m.measure_id)}
                          measureId={m.measure_id}
                          title={m.title}
                          summary={m.summary}
                          category={m.category}
                          estimatedImpact={m.personal_annual_usd}
                        />
                      ))}
              </div>
            </motion.div>

            <AnimatePresence mode="wait">
              {selected && (
                <div className="w-full lg:w-80 xl:w-96 lg:flex-shrink-0 lg:sticky lg:top-20">
                  <AnnotationPanel measure={selected} onClose={() => setSelectedId(null)} onViewFull={() => handleViewFull(selected)} />
                </div>
              )}
            </AnimatePresence>
          </div>
        )}
      </div>
    </div>
  );
}
