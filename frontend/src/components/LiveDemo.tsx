import { useEffect, useState } from "react";
import { AnimatePresence, motion, useInView } from "framer-motion";
import { useRef } from "react";
import { BookOpen } from "lucide-react";
import { fetchDistrict } from "../api/district";
import type { BillImpactEstimate, BillSummary } from "../types/bill";

// A fixed, real bill + three real saved profiles (created once against this
// backend). Unlike the rest of the app, the summary/impact text below is
// hand-written rather than Groq-generated — written directly from the
// bill's actual text (congress.gov, H.R. 3298, 119th Congress, sections
// 2-4) so the landing page demo works instantly and doesn't spend the
// shared Groq token budget on every pageview. It's still grounded in the
// real bill, just not live-generated — see the disclaimer text below.
const DEMO_BILL_ID = "119-hr-3298";
const DEMO_BILL_LABEL = "H.R. 3298 — Know Before You Owe Federal Student Loan Act of 2025";

const DEMO_DISCLAIMER =
  "This example is written directly from the bill's real text, not live-generated — it isn't official CBO/JCT analysis, legal advice, or financial advice.";
const DEMO_GENERATED_AT = "2026-08-06T00:00:00Z";

const DEMO_SUMMARY: BillSummary = {
  bill_id: DEMO_BILL_ID,
  summary:
    "This bill requires a clearer pre-loan counseling disclosure before every new federal student loan you take out — not just your first — comparing your estimated monthly payment to your likely income and living expenses. It also requires quarterly account statements while your loans aren't yet in repayment, such as while you're in school.",
  section_numbers: ["2", "3"],
  disclaimer: DEMO_DISCLAIMER,
  generated_at: DEMO_GENERATED_AT,
};

const DEMO_PROFILES = [
  {
    id: "e20e2c6f8aae4fbe83913526916b89e7",
    name: "Full-time student",
    detail: "$0–25k · federal loans",
    zip: "10025",
  },
  {
    id: "011a783f60c54d7b98d18cd9c11b2acb",
    name: "Not a student",
    detail: "$75–100k · no loans",
    zip: "60614",
  },
  {
    id: "282debadd4ff44c785081ad623facaaf",
    name: "Part-time student",
    detail: "$25–50k · private loans",
    zip: "94110",
  },
] as const;

const DEMO_IMPACTS: Record<string, BillImpactEstimate> = {
  // Full-time student, federal loans — both provisions apply directly.
  "e20e2c6f8aae4fbe83913526916b89e7": {
    bill_id: DEMO_BILL_ID,
    profile_id: "e20e2c6f8aae4fbe83913526916b89e7",
    applies: true,
    points: [
      {
        reasoning:
          "Since you're taking out federal student loans, you'd get this pre-loan counseling before every new loan — not just your first — including an estimate of your future monthly payment measured against your likely income after taxes and living expenses, based on your program of study.",
        section_number: "2",
      },
      {
        reasoning:
          "While you're a full-time student and not yet required to make payments, your lender would have to send you a quarterly statement showing your balance, interest rate, and interest accrued so far.",
        section_number: "3",
      },
    ],
    disclaimer: DEMO_DISCLAIMER,
    generated_at: DEMO_GENERATED_AT,
  },
  // Not a student, no loans — bill only touches federal student loan
  // borrowers, so nothing in it applies here.
  "011a783f60c54d7b98d18cd9c11b2acb": {
    bill_id: DEMO_BILL_ID,
    profile_id: "011a783f60c54d7b98d18cd9c11b2acb",
    applies: false,
    points: [],
    disclaimer: DEMO_DISCLAIMER,
    generated_at: DEMO_GENERATED_AT,
  },
  // Part-time student with private loans — the bill amends federal
  // (Title IV/Higher Education Act) loan requirements only, so it doesn't
  // reach a purely private loan.
  "282debadd4ff44c785081ad623facaaf": {
    bill_id: DEMO_BILL_ID,
    profile_id: "282debadd4ff44c785081ad623facaaf",
    applies: false,
    points: [],
    disclaimer: DEMO_DISCLAIMER,
    generated_at: DEMO_GENERATED_AT,
  },
};

export function LiveDemo() {
  const [activeIndex, setActiveIndex] = useState(0);
  const [districtLabel, setDistrictLabel] = useState<string | null>(null);
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: "-80px" });

  const activeProfile = DEMO_PROFILES[activeIndex];
  const impact = DEMO_IMPACTS[activeProfile.id];

  useEffect(() => {
    let cancelled = false;
    setDistrictLabel(null);

    fetchDistrict(activeProfile.zip)
      .then((result) => {
        if (!cancelled) setDistrictLabel(`${result.state_abbr} · ${result.district_label}`);
      })
      .catch(() => {
        if (!cancelled) setDistrictLabel(null);
      });

    return () => {
      cancelled = true;
    };
  }, [activeProfile.zip]);

  return (
    <section className="noise-bg-light relative overflow-hidden bg-[#EDE9DF] -mx-10 px-6 md:px-12 py-24 border-t border-zinc-200">
      <div
        className="absolute top-0 right-0 pointer-events-none opacity-35"
        style={{
          width: 480,
          height: 400,
          background: "radial-gradient(ellipse, #BFDBFE 0%, transparent 68%)",
          borderRadius: "40% 60% 50% 50% / 55% 45% 55% 45%",
          transform: "translate(22%, -28%) rotate(8deg)",
        }}
      />
      <div
        className="absolute bottom-0 left-0 pointer-events-none opacity-25"
        style={{
          width: 380,
          height: 320,
          background: "radial-gradient(ellipse, #FCA5A5 0%, transparent 68%)",
          borderRadius: "55% 45% 35% 65% / 45% 55% 45% 55%",
          transform: "translate(-18%, 28%) rotate(-6deg)",
        }}
      />
      <div className="relative z-10 max-w-5xl mx-auto">
        <div className="text-center mb-12">
          <div className="flex items-center justify-center gap-4 mb-3">
            <div className="h-px w-8 bg-zinc-400/50" />
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-zinc-500">Live demo</span>
            <div className="h-px w-8 bg-zinc-400/50" />
          </div>
          <h2 className="text-3xl md:text-5xl font-black text-zinc-900 tracking-[-0.03em]" style={{ fontFamily: "var(--font-syne)" }}>
            Same bill.{" "}
            <span className="font-normal italic" style={{ fontFamily: "var(--font-newsreader)", color: "#DC2626" }}>
              different impact.
            </span>
          </h2>
          <p className="text-zinc-500 mt-3 text-base max-w-md mx-auto">
            Switch profiles and watch the explanation adapt — same bill, same real text, checked against a different
            situation each time.
          </p>
        </div>

        <motion.div
          ref={ref}
          initial={{ opacity: 0, y: 48 }}
          animate={inView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
          className="w-full max-w-3xl mx-auto"
        >
          <div
            className="rounded-2xl overflow-hidden"
            style={{
              boxShadow:
                "0 1px 2px rgba(0,0,0,0.04), 0 4px 12px rgba(0,0,0,0.07), 0 16px 40px rgba(0,0,0,0.08), 0 40px 80px rgba(0,0,0,0.05)",
              border: "1px solid rgba(0,0,0,0.10)",
            }}
          >
            <div
              className="px-4 py-3 flex items-center gap-3 border-b"
              style={{ background: "linear-gradient(180deg, #E6E2D9 0%, #DAD5CB 100%)", borderColor: "rgba(0,0,0,0.10)" }}
            >
              <div className="flex gap-1.5">
                <div className="w-3 h-3 rounded-full" style={{ background: "#FF5F57", boxShadow: "inset 0 0.5px 0.75px rgba(255,255,255,0.5), 0 0.5px 1.5px rgba(0,0,0,0.28)" }} />
                <div className="w-3 h-3 rounded-full" style={{ background: "#FFBD2E", boxShadow: "inset 0 0.5px 0.75px rgba(255,255,255,0.5), 0 0.5px 1.5px rgba(0,0,0,0.28)" }} />
                <div className="w-3 h-3 rounded-full" style={{ background: "#28C840", boxShadow: "inset 0 0.5px 0.75px rgba(255,255,255,0.5), 0 0.5px 1.5px rgba(0,0,0,0.28)" }} />
              </div>
              <div
                className="flex-1 rounded px-3 py-1 text-xs text-zinc-400 font-mono border"
                style={{ background: "rgba(255,255,255,0.60)", borderColor: "rgba(0,0,0,0.11)" }}
              >
                billcheck.app/bills/{DEMO_BILL_ID}
              </div>
            </div>

            <div className="px-4 py-2 border-b flex items-center gap-1.5 flex-wrap" style={{ background: "#F0EDE6", borderColor: "rgba(0,0,0,0.08)" }}>
              <span className="text-[9px] font-mono text-zinc-400 uppercase tracking-widest mr-1">Profile:</span>
              <div className="inline-flex rounded-lg overflow-hidden p-0.5 gap-0.5" style={{ background: "rgba(0,0,0,0.08)" }}>
                {DEMO_PROFILES.map((profile, i) => (
                  <button
                    key={profile.id}
                    type="button"
                    onClick={() => setActiveIndex(i)}
                    className="px-3 py-1 text-[10px] font-semibold rounded-md transition-all duration-150"
                    style={
                      activeIndex === i
                        ? { background: "#fff", color: "#18181b", boxShadow: "0 1px 3px rgba(0,0,0,0.12)" }
                        : { background: "transparent", color: "#78716c" }
                    }
                  >
                    {profile.name} · {profile.detail}
                  </button>
                ))}
              </div>
            </div>

            <div className="bg-[#F9F7F2] p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <p className="text-[10px] text-zinc-400 uppercase tracking-wider mb-0.5">Bill</p>
                  <h3 className="font-bold text-zinc-900 text-lg">{DEMO_BILL_LABEL}</h3>
                  {districtLabel && <p className="text-xs text-zinc-400 mt-1">Profile's district: {districtLabel}</p>}
                </div>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={activeIndex}
                    initial={{ scale: 0.85, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    exit={{ scale: 0.85, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className={`px-4 py-2 rounded-full text-sm font-bold flex-shrink-0 ${
                      impact.applies ? "bg-red-100 text-red-700" : "bg-green-100 text-green-700"
                    }`}
                  >
                    {impact.applies ? "Applies to you" : "Doesn't apply"}
                  </motion.div>
                </AnimatePresence>
              </div>

              <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 mb-3">
                <div className="flex items-center gap-2 mb-2">
                  <BookOpen className="w-3.5 h-3.5 text-blue-600" />
                  <span className="text-[10px] font-semibold text-blue-600 uppercase tracking-wider">In Simple Terms</span>
                </div>
                <p className="text-sm text-zinc-700 leading-relaxed">
                  {DEMO_SUMMARY.summary} <span className="text-zinc-400">(Sec. {DEMO_SUMMARY.section_numbers.join(", ")})</span>
                </p>
              </div>

              <div className="bg-white border border-zinc-200 rounded-xl p-4">
                <p className="text-[10px] text-zinc-400 uppercase tracking-wider mb-1.5 font-medium">Your Impact</p>
                <AnimatePresence mode="wait">
                  <motion.div key={activeIndex} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
                    {impact.applies && impact.points.length > 0 ? (
                      impact.points.map((point) => (
                        <p key={point.section_number} className="text-sm font-semibold text-zinc-900 leading-snug mb-2 last:mb-0">
                          {point.reasoning} <span className="text-zinc-400 font-normal">(Sec. {point.section_number})</span>
                        </p>
                      ))
                    ) : (
                      <p className="text-sm text-zinc-400">Nothing in this bill plausibly affects this profile's finances.</p>
                    )}
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>
          </div>

          <p className="text-center text-zinc-400 text-xs mt-4 font-mono">
            toggle profiles above — watch the explanation adapt in real time
          </p>
        </motion.div>
      </div>
    </section>
  );
}
