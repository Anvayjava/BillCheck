import { useEffect, useRef } from "react";
import { motion, useInView, animate } from "framer-motion";
import { useCandidProfile } from "../hooks/useCandidProfile";
import { useCandidExplanation } from "../hooks/useCandidExplanation";
import { CitationSection } from "./CitationSection";
import { prettifyTitle } from "../lib/candidUtils";
import type { BudgetShift } from "../types/ballot";

const POP: Record<string, string> = {
  environment: "#16A34A",
  education: "#DC2626",
  transportation: "#2563EB",
  public_safety: "#EA580C",
  housing: "#7C3AED",
  healthcare: "#DB2777",
  economy: "#CA8A04",
  other: "#475569",
};

const TINT: Record<string, string> = {
  environment: "#BBF7D0",
  education: "#FECACA",
  transportation: "#BFDBFE",
  public_safety: "#FED7AA",
  housing: "#EDE9FE",
  healthcare: "#FBCFE8",
  economy: "#FEF08A",
  other: "#E2E8F0",
};

const CAT_ICONS: Record<string, string> = {
  education: "📚",
  housing: "🏠",
  transportation: "🚌",
  public_safety: "🛡",
  environment: "🌿",
  healthcare: "❤️",
  economy: "💼",
  other: "📋",
};

const CARD_SHADOW = "0 1px 2px rgba(60,40,20,0.04), 0 6px 18px rgba(60,40,20,0.07), 0 24px 48px rgba(60,40,20,0.04)";
const WARM_BORDER = "1px solid rgba(180,155,120,0.24)";

function safeAnnual(s: BudgetShift): number {
  const v = +s.personal_annual_usd;
  if (isFinite(v)) return v;
  const d = +s.delta_pct;
  if (isFinite(d)) return Math.round(d * 50);
  return 0;
}

function formatImpact(dollars: number): string {
  const safe = isFinite(+dollars) ? +dollars : 0;
  const abs = Math.abs(safe);
  const sign = safe >= 0 ? "+" : "−";
  if (abs >= 1000) return `${sign}$${(abs / 1000).toFixed(1)}k`;
  return `${sign}$${abs.toFixed(0)}`;
}

function detectCategory(measureId: string, title: string, shifts: BudgetShift[] = []): string {
  const hay = (measureId + " " + title).toLowerCase();
  const found = Object.keys(POP).find((k) => hay.includes(k.replace("_", " ")));
  if (found) return found;
  if (shifts.length > 0) {
    const sorted = [...shifts].sort((a, b) => Math.abs(safeAnnual(b)) - Math.abs(safeAnnual(a)));
    if (sorted[0]?.category) return sorted[0].category;
  }
  return "other";
}

function OdometerValue({ value, delay = 0, duration = 1.1 }: { value: number; delay?: number; duration?: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });

  useEffect(() => {
    if (!inView || !ref.current) return;
    const node = ref.current;
    const safe = isFinite(+value) ? +value : 0;
    const abs = Math.abs(safe);
    const sign = safe >= 0 ? "+" : "−";
    const ctrl = animate(0, abs, {
      duration,
      delay,
      ease: "easeOut",
      onUpdate(v) {
        node.textContent = abs >= 1000 ? `${sign}$${(v / 1000).toFixed(1)}k` : `${sign}$${Math.round(v)}`;
      },
    });
    return () => ctrl.stop();
  }, [inView, value, delay, duration]);

  const safe = isFinite(+value) ? +value : 0;
  return <span ref={ref}>{formatImpact(safe)}</span>;
}

function BudgetBar({ shift, maxAbs, index }: { shift: BudgetShift & { _annual: number }; maxAbs: number; index: number }) {
  const color = POP[shift.category] ?? POP.other;
  const tint = TINT[shift.category] ?? TINT.other;
  const pct = Math.round((Math.abs(shift._annual) / maxAbs) * 100);
  const isPos = shift._annual >= 0;
  const rowDelay = 0.08 + index * 0.07;

  return (
    <motion.div
      className="flex items-center gap-3"
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: rowDelay, duration: 0.35, ease: "easeOut" }}
    >
      <span style={{ fontSize: 12, fontWeight: 500, color: "#78716C", width: 104, flexShrink: 0, textTransform: "capitalize", letterSpacing: "0.01em" }}>
        {shift.category.replace(/_/g, " ")}
      </span>

      <div className="flex-1 rounded-full overflow-hidden" style={{ height: 6, background: isPos ? tint : `${color}18` }}>
        <motion.div
          style={{
            height: "100%",
            borderRadius: 99,
            background: isPos ? color : `repeating-linear-gradient(45deg,${color},${color} 2px,transparent 2px,transparent 5px)`,
          }}
          initial={{ width: "0%" }}
          animate={{ width: `${pct}%` }}
          transition={{ type: "spring", stiffness: 52, damping: 18, delay: rowDelay + 0.05 }}
        />
      </div>

      <span style={{ fontSize: 12, fontWeight: 700, fontVariantNumeric: "tabular-nums", width: 60, textAlign: "right", flexShrink: 0, color: isPos ? "#15803D" : "#B91C1C" }}>
        <OdometerValue value={shift._annual} delay={rowDelay + 0.05} duration={0.9} />
        /yr
      </span>
    </motion.div>
  );
}

function Skeleton() {
  const warm = "rgba(180,155,120,0.1)";
  return (
    <div className="flex flex-col gap-5 animate-pulse">
      {[18, 36, 230, 130, 190].map((h, i) => (
        <div key={i} style={{ height: h, borderRadius: 16, background: warm }} />
      ))}
    </div>
  );
}

function ConfidenceSeal({ score, catColor }: { score: number; catColor: string }) {
  const pct = Math.round(score * 100);
  const circ = 163.4;
  const arc = (score * circ).toFixed(1);
  return (
    <div className="absolute top-5 right-5 flex items-center justify-center" style={{ width: 68, height: 68 }} title={`${pct}% confidence`}>
      <svg viewBox="0 0 72 72" className="absolute inset-0 w-full h-full" style={{ transform: "rotate(-90deg)" }}>
        <circle cx="36" cy="36" r="30" fill="white" />
        <circle cx="36" cy="36" r="34" fill="none" stroke={catColor} strokeWidth="1" strokeDasharray="3.5 2.5" opacity="0.4" />
        <circle cx="36" cy="36" r="26" fill="none" stroke={catColor} strokeWidth="3" opacity="0.12" strokeDasharray={`${circ} 0`} />
        <circle cx="36" cy="36" r="26" fill="none" stroke={catColor} strokeWidth="3" strokeLinecap="round" strokeDasharray={`${arc} ${circ}`} />
      </svg>
      <div className="relative flex flex-col items-center justify-center">
        <span style={{ fontFamily: "Georgia, serif", fontSize: 16, fontWeight: 700, color: "#1C1917", lineHeight: 1 }}>{pct}%</span>
        <span style={{ fontSize: 7, letterSpacing: "0.13em", textTransform: "uppercase", color: catColor, fontWeight: 700, lineHeight: 1, marginTop: 3 }}>
          verified
        </span>
      </div>
    </div>
  );
}

interface MeasurePageProps {
  measureId: string;
  onBack: () => void;
  backLabel?: string;
}

export function MeasurePage({ measureId, onBack, backLabel = "Back to ballot" }: MeasurePageProps) {
  const { profile } = useCandidProfile();
  const { data, isLoading, error } = useCandidExplanation(measureId, profile);

  const safeShifts = (data?.budget_shifts ?? []).map((s) => ({ ...s, _annual: safeAnnual(s) }));
  const netAnnual = safeShifts.reduce((sum, s) => sum + s._annual, 0);
  const netPositive = netAnnual >= 0;
  const category = data ? detectCategory(measureId, data.measure_title, data.budget_shifts) : "other";
  const catColor = POP[category] ?? POP.other;
  const maxAbs = Math.max(...safeShifts.map((s) => Math.abs(s._annual)), 1);

  return (
    <div style={{ background: "#F4F1EA", minHeight: "100vh" }} className="-mx-10 px-10">
      <div className="fixed inset-0 pointer-events-none overflow-hidden" style={{ zIndex: 0 }} aria-hidden>
        <div style={{ position: "absolute", width: 700, height: 700, borderRadius: "50%", background: `radial-gradient(circle, ${catColor}0D 0%, transparent 65%)`, top: -160, right: -160 }} />
        <div style={{ position: "absolute", width: 520, height: 520, borderRadius: "50%", background: "radial-gradient(circle, rgba(202,138,4,0.07) 0%, transparent 68%)", bottom: 60, left: -100 }} />
      </div>

      <div className="relative max-w-3xl mx-auto px-4 py-8" style={{ zIndex: 1 }}>
        <div className="flex items-center justify-between mb-8">
          <motion.button
            type="button"
            onClick={onBack}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
            className="flex items-center gap-1.5"
            style={{
              fontSize: 12,
              fontWeight: 600,
              color: "#6B6560",
              padding: "7px 14px 7px 10px",
              borderRadius: 99,
              background: "rgba(180,155,120,0.09)",
              border: WARM_BORDER,
              cursor: "pointer",
              transition: "background 0.15s, color 0.15s",
            }}
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth={2.5} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
            </svg>
            {backLabel}
          </motion.button>

          {profile?.zip_code && (
            <span
              className="inline-flex items-center gap-1"
              style={{
                fontSize: 11,
                fontWeight: 600,
                color: "#78716C",
                background: "rgba(180,155,120,0.09)",
                border: WARM_BORDER,
                borderRadius: 99,
                padding: "5px 9px 5px 7px",
                letterSpacing: "0.01em",
              }}
            >
              <svg className="w-3 h-3 mr-0.5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
              {profile.zip_code}
            </span>
          )}
        </div>

        {isLoading && <Skeleton />}

        {!isLoading && !data && (
          <div style={{ background: "#FEF2F2", borderRadius: 16, border: "1px solid #FECACA", padding: "20px 24px" }}>
            <p style={{ fontFamily: "Georgia, serif", fontSize: 15, fontWeight: 700, color: "#DC2626", marginBottom: 4 }}>Could not load explanation</p>
            <p style={{ fontSize: 12, color: "#EF4444" }}>{error?.message ?? "Backend may not be running on port 8000"}</p>
          </div>
        )}

        {data && (
          <div className="flex flex-col gap-9">
            <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, ease: "easeOut" }}>
              <div className="flex flex-wrap items-center gap-2 mb-3">
                <span
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full"
                  style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.09em", textTransform: "uppercase", backgroundColor: `${catColor}16`, color: catColor }}
                >
                  <span>{CAT_ICONS[category]}</span>
                  {category.replace(/_/g, " ")}
                </span>
              </div>

              <h1 style={{ fontFamily: "var(--font-serif, Georgia, \"Times New Roman\", serif)", fontSize: 27, fontWeight: 700, lineHeight: 1.22, letterSpacing: "-0.015em", color: "#1C1917" }}>
                {prettifyTitle(data.measure_title, measureId)}
              </h1>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05, duration: 0.45, ease: "easeOut" }}
              style={{ borderRadius: 24, overflow: "hidden", border: WARM_BORDER, boxShadow: CARD_SHADOW }}
            >
              <div className="flex flex-col">
                <div className="p-7 pb-5" style={{ background: "#FFFFFF" }}>
                  <div className="flex items-center gap-2.5 mb-4">
                    <div style={{ width: 3, height: 16, borderRadius: 99, background: "#2563EB", flexShrink: 0 }} />
                    <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#2563EB" }}>Official Summary</p>
                  </div>
                  <p style={{ fontSize: 14, color: "#3C3530", lineHeight: 1.78 }}>{data.plain_english_summary}</p>
                </div>
              </div>
            </motion.div>

            {data.personal_impact_statement && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.1, duration: 0.45, ease: "easeOut" }}
                style={{ borderRadius: 20, border: `1px solid ${catColor}28`, background: "#FFFFFF", boxShadow: CARD_SHADOW, overflow: "hidden" }}
              >
                <div style={{ background: `${catColor}0D`, borderBottom: `1px solid ${catColor}1A`, padding: "14px 24px", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <div style={{ width: 3, height: 16, borderRadius: 99, flexShrink: 0, background: netPositive ? "#16A34A" : "#DC2626" }} />
                    <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: netPositive ? "#15803D" : "#B91C1C" }}>
                      What This Means For You
                    </p>
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    {profile?.housing_status && (
                      <span style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.04em", padding: "3px 9px", borderRadius: 99, background: "rgba(180,155,120,0.12)", color: "#78716C" }}>
                        {profile.housing_status === "renter" ? "🏠 Renter" : profile.housing_status === "owner" ? "🏡 Owner" : "🏢 Other"}
                      </span>
                    )}
                    {profile?.household_income_bracket && (
                      <span style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.04em", padding: "3px 9px", borderRadius: 99, background: "rgba(180,155,120,0.12)", color: "#78716C" }}>
                        💰 {profile.household_income_bracket.replace(/_/g, " ")}
                      </span>
                    )}
                    {profile?.has_children && (
                      <span style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.04em", padding: "3px 9px", borderRadius: 99, background: "rgba(180,155,120,0.12)", color: "#78716C" }}>
                        👶 Has children
                      </span>
                    )}
                    {profile?.zip_code && (
                      <span style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.04em", padding: "3px 9px", borderRadius: 99, background: "rgba(180,155,120,0.12)", color: "#78716C" }}>
                        📍 {profile.zip_code}
                      </span>
                    )}
                  </div>
                </div>

                <div style={{ padding: "22px 24px", position: "relative" }}>
                  {data.confidence_score != null && data.confidence_score >= 0.5 && <ConfidenceSeal score={data.confidence_score} catColor={catColor} />}
                  <p style={{ fontSize: 14, color: "#3C3530", lineHeight: 1.82, paddingRight: 76 }}>{data.personal_impact_statement}</p>
                  {data.citations?.length ? (
                    <p style={{ fontSize: 11, color: "#A8A09A", marginTop: 14 }}>
                      Based on {data.citations.length} cited source{data.citations.length !== 1 ? "s" : ""}
                    </p>
                  ) : null}
                </div>
              </motion.div>
            )}

            {safeShifts.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.13, duration: 0.45, ease: "easeOut" }}
                style={{ borderRadius: 20, border: WARM_BORDER, background: "#FFFFFF", padding: "26px 28px", boxShadow: CARD_SHADOW }}
              >
                <div className="flex items-start justify-between mb-6">
                  <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#A8A09A", paddingTop: 4 }}>
                    Estimated Budget Impact
                  </p>

                  <div style={{ textAlign: "right" }}>
                    <div style={{ fontFamily: "var(--font-serif, Georgia, \"Times New Roman\", serif)", fontSize: 22, fontWeight: 700, lineHeight: 1, fontVariantNumeric: "tabular-nums", color: netPositive ? "#15803D" : "#B91C1C" }}>
                      <OdometerValue value={netAnnual} delay={0.18} duration={0.65} />/yr
                    </div>
                    <div style={{ fontSize: 10, color: "#A8A09A", marginTop: 4, letterSpacing: "0.07em", textTransform: "uppercase" }}>est. annual impact</div>
                  </div>
                </div>

                <div className="flex flex-col gap-3">
                  {safeShifts.map((shift, i) => (
                    <BudgetBar key={shift.category} shift={shift} maxAbs={maxAbs} index={i} />
                  ))}
                </div>

                <p style={{ fontSize: 11, color: "#B8B0A8", marginTop: 20, lineHeight: 1.65, borderTop: "1px solid rgba(180,155,120,0.14)", paddingTop: 16 }}>
                  Estimates calculated for income under $50k in ZIP {profile?.zip_code ?? "—"}. Figures are projections, not guarantees.
                </p>
              </motion.div>
            )}

            {data.citations && data.citations.length > 0 && (
              <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2, duration: 0.4, ease: "easeOut" }}>
                <CitationSection citations={data.citations} catColor={catColor} />
              </motion.div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
