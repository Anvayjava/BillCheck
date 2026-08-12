import { useEffect, useRef, useState } from "react";
import { motion, useInView } from "framer-motion";
import { BookOpen, CheckCircle2, FileSearch, MapPinned } from "lucide-react";
import { fetchBills } from "../api/bills";
import { fetchStats, type BillStats } from "../api/stats";
import type { Bill } from "../types/bill";
import { billCallNumber } from "../utils/billLabel";
import { LiveDemo } from "./LiveDemo";

interface LandingPageProps {
  onSetUpProfile: () => void;
}

const FEATURES = [
  {
    icon: FileSearch,
    title: "Real bills, straight from Congress",
    desc: "Every bill is synced live from api.congress.gov — nothing hardcoded, nothing made up. Each card links back to the real page on congress.gov.",
    color: "#2563EB",
  },
  {
    icon: BookOpen,
    title: "Plain English, with receipts",
    desc: "Each bill gets a short, plain-language summary generated from its actual text, citing the exact section it came from — so you can always check the source yourself.",
    color: "#16A34A",
  },
  {
    icon: MapPinned,
    title: "Localized to where you live",
    desc: "Enter your ZIP code and we'll resolve your real congressional district using the Census Bureau's own data, then show you bills from your actual House rep and senators.",
    color: "#D97706",
  },
  {
    icon: CheckCircle2,
    title: "Built to avoid fabrication",
    desc: "Summaries are checked against the bill's real text before they're shown — if a citation or a dollar figure isn't actually in the bill, it gets rejected, not displayed.",
    color: "#DC2626",
  },
];

const STEPS = [
  {
    title: "Set up your ballot",
    desc: "Enter your ZIP code and a few basics about your situation — housing status, income, family, and topics you care about.",
  },
  {
    title: "We find your district",
    desc: "Your ZIP is resolved to your real congressional district and delegation through the Census Bureau's own geocoder — no guessing.",
  },
  {
    title: "Bills get summarized",
    desc: "Every bill is pulled live from congress.gov and reduced to a one- or two-sentence plain-English summary that cites the exact section it came from.",
  },
  {
    title: "You see what applies to you",
    desc: "Bills from your delegation are surfaced first, and every summary links back to its source — so you're never taking our word for it.",
  },
];

function FeatureCard({
  icon: Icon,
  title,
  desc,
  color,
  index,
}: (typeof FEATURES)[number] & { index: number }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const topOffsets = ["mt-0", "mt-5", "mt-0", "mt-5"];

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 32 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.09, ease: [0.22, 1, 0.36, 1] }}
      className={`flex flex-col gap-4 p-6 rounded-xl border border-zinc-200/70 bg-[#FEFDF9] hover:shadow-md hover:-translate-y-0.5 transition-all duration-300 cursor-default ${topOffsets[index]}`}
      style={{ borderLeftWidth: 2, borderLeftColor: color + "55" }}
    >
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0" style={{ background: color + "12" }}>
          <Icon className="w-4 h-4" style={{ color }} />
        </div>
        <div className="h-px flex-1" style={{ background: `linear-gradient(90deg, ${color}30, transparent)` }} />
      </div>
      <div>
        <h3 className="font-bold text-zinc-900 text-[15px] mb-1.5 tracking-tight">{title}</h3>
        <p className="text-zinc-500 text-sm leading-relaxed">{desc}</p>
      </div>
    </motion.div>
  );
}

function StepItem({ title, desc, index }: { title: string; desc: string; index: number }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: "-60px" });
  const colors = ["#2563EB", "#16A34A", "#DC2626", "#D97706"];
  const offsets = ["md:ml-0", "md:ml-14", "md:ml-6", "md:ml-20"];

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 20 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: [0.22, 1, 0.36, 1] }}
      className={`flex gap-5 items-start ${offsets[index]} pb-9 border-b border-zinc-100/80 last:border-0 last:pb-0`}
    >
      <div className="flex-shrink-0 w-12 text-right pt-0.5 hidden md:block">
        <span
          style={{
            fontFamily: "var(--font-newsreader)",
            fontSize: 48,
            fontStyle: "italic",
            color: colors[index],
            opacity: 0.18,
            lineHeight: 1,
            display: "block",
            letterSpacing: "-0.02em",
          }}
        >
          {index + 1}
        </span>
      </div>
      <div className="flex-1">
        <div className="w-6 h-[1.5px] mb-3 rounded-full" style={{ background: colors[index] }} />
        <h3 className="font-bold text-zinc-900 text-[15px] mb-1.5 tracking-tight">{title}</h3>
        <p className="text-zinc-500 text-sm leading-relaxed">{desc}</p>
      </div>
    </motion.div>
  );
}

export function LandingPage({ onSetUpProfile }: LandingPageProps) {
  const [stats, setStats] = useState<BillStats | null>(null);
  const [tickerBills, setTickerBills] = useState<Bill[]>([]);

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch(() => setStats(null));
    fetchBills({}, { limit: 12 })
      .then(setTickerBills)
      .catch(() => setTickerBills([]));
  }, []);

  function scrollToHowItWorks() {
    document.getElementById("how-it-works")?.scrollIntoView({ behavior: "smooth" });
  }

  // Doubled so the CSS marquee can loop seamlessly at -50% instead of
  // needing to know the exact pixel width of one pass.
  const tickerItems = [...tickerBills, ...tickerBills];

  return (
    <div>
      {/* ── HERO ── */}
      <section className="noise-bg-light relative min-h-[90vh] flex flex-col overflow-hidden bg-[#F9F7F2] -mx-10 px-10 rounded-3xl">
        <div
          className="absolute top-0 right-0 pointer-events-none opacity-50"
          style={{
            width: 580,
            height: 480,
            background: "radial-gradient(ellipse at 65% 35%, #BFDBFE 0%, transparent 65%)",
            borderRadius: "30% 70% 55% 45% / 60% 38% 62% 40%",
            transform: "translate(18%, -22%) rotate(14deg)",
          }}
        />
        <div
          className="absolute bottom-0 left-0 pointer-events-none opacity-40"
          style={{
            width: 520,
            height: 440,
            background: "radial-gradient(ellipse at 35% 68%, #FCA5A5 0%, transparent 62%)",
            borderRadius: "62% 38% 28% 72% / 48% 62% 38% 52%",
            transform: "translate(-18%, 22%) rotate(-10deg)",
          }}
        />
        <div
          className="absolute pointer-events-none opacity-35"
          style={{
            width: 260,
            height: 220,
            top: "38%",
            left: "30%",
            background: "radial-gradient(ellipse, #FDE68A 0%, transparent 70%)",
            borderRadius: "42% 58% 62% 38% / 52% 32% 68% 48%",
            transform: "rotate(28deg)",
          }}
        />
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            backgroundImage: "radial-gradient(circle, rgba(0,0,0,0.07) 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />

        {tickerItems.length > 0 && (
          <div className="relative overflow-hidden border-y border-zinc-200/80 py-2.5 bg-white/60 backdrop-blur-sm" aria-hidden="true">
            <div className="flex animate-ticker whitespace-nowrap will-change-transform">
              {tickerItems.map((bill, index) => (
                <span
                  key={`${bill.id}-${index}`}
                  className="mx-8 text-[11px] font-mono text-zinc-400 tracking-[0.12em] uppercase flex items-center gap-3 flex-shrink-0"
                >
                  <span
                    className={`w-1 h-1 rotate-45 inline-block flex-shrink-0 ${["bg-blue-400", "bg-green-400", "bg-red-400", "bg-yellow-400"][index % 4]}`}
                  />
                  {billCallNumber(bill)} — {bill.title}
                </span>
              ))}
            </div>
          </div>
        )}

        <div className="relative z-10 flex-1 flex flex-col items-center justify-center text-center px-6 py-16">
          {stats && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
              className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-zinc-200 bg-white/80 text-zinc-500 text-xs font-medium tracking-wide uppercase mb-8 shadow-sm backdrop-blur-sm"
              style={{ borderLeftWidth: 2, borderLeftColor: "#22c55e" }}
            >
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
              Built on {stats.total_bills.toLocaleString()}+ real bills from congress.gov
            </motion.div>
          )}

          <motion.h1
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.1, ease: [0.22, 1, 0.36, 1] }}
            className="text-5xl md:text-7xl lg:text-[72px] font-black leading-[0.92] tracking-[-0.05em] text-zinc-900 max-w-4xl mb-6"
            style={{ fontFamily: "var(--font-syne)" }}
          >
            CONGRESS MOVES FAST.
            <br />
            <span
              style={{
                fontFamily: "var(--font-newsreader)",
                color: "#2563EB",
                fontStyle: "italic",
                fontWeight: 400,
                letterSpacing: "-0.01em",
              }}
            >
              know what it means for you
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="text-zinc-500 text-lg md:text-xl max-w-xl leading-relaxed mb-10"
          >
            BillCheck turns real bills from congress.gov into plain-language summaries you can
            actually verify — then shows you which ones come from your own district's delegation.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.34, ease: [0.22, 1, 0.36, 1] }}
            className="flex flex-col sm:flex-row gap-3 items-center"
          >
            <button
              type="button"
              onClick={onSetUpProfile}
              className="px-8 py-3.5 rounded-full font-semibold text-white text-sm bg-zinc-900 hover:bg-zinc-800 hover:scale-[1.02] active:scale-[0.98] transition-all"
              style={{ boxShadow: "0 1px 2px rgba(0,0,0,0.15), 0 4px 12px rgba(0,0,0,0.12), inset 0 1px 0 rgba(255,255,255,0.06)" }}
            >
              Start my ballot →
            </button>
            <button
              type="button"
              onClick={scrollToHowItWorks}
              className="px-8 py-3.5 rounded-full font-semibold text-zinc-600 text-sm border border-zinc-300/80 bg-white/70 hover:bg-white transition-all backdrop-blur-sm"
            >
              How it works ↓
            </button>
          </motion.div>

          {stats && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.8, delay: 0.55 }}
              className="flex flex-wrap justify-center gap-10 mt-16 pt-10 border-t border-zinc-200/70"
            >
              {[
                { n: `${stats.total_bills.toLocaleString()}+`, label: "Bills tracked", color: "#2563EB" },
                { n: `${stats.total_topics}`, label: "Policy topics", color: "#16A34A" },
                { n: `${stats.total_states}`, label: "States represented", color: "#DC2626" },
              ].map(({ n, label, color }) => (
                <div key={label} className="text-center flex flex-col items-center gap-1.5">
                  <div className="w-3 h-[2px] rounded-full mb-0.5" style={{ background: color }} />
                  <div className="text-2xl font-black text-zinc-900" style={{ fontFamily: "var(--font-syne)", color }}>
                    {n}
                  </div>
                  <div className="text-xs text-zinc-400">{label}</div>
                </div>
              ))}
            </motion.div>
          )}
        </div>
      </section>

      {/* ── DEMO ── */}
      <LiveDemo />

      {/* ── HOW IT WORKS ── */}
      <section id="how-it-works" className="noise-bg-light relative overflow-hidden bg-[#F9F7F2] -mx-10 px-6 md:px-12 py-24 mt-10 rounded-3xl">
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            backgroundImage: "radial-gradient(circle, rgba(0,0,0,0.055) 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />
        <div className="relative z-10 max-w-3xl mx-auto">
          <div className="text-center mb-16">
            <div className="flex items-center justify-center gap-4 mb-3">
              <div className="h-px w-8 bg-zinc-300" />
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-zinc-400">Under the hood</span>
              <div className="h-px w-8 bg-zinc-300" />
            </div>
            <h2 className="text-3xl md:text-5xl font-black text-zinc-900 tracking-[-0.03em]" style={{ fontFamily: "var(--font-syne)" }}>
              How it works
            </h2>
          </div>

          <div className="flex flex-col gap-0">
            {STEPS.map((step, i) => (
              <StepItem key={step.title} {...step} index={i} />
            ))}
          </div>

          <div className="text-center mt-16">
            <button
              type="button"
              onClick={onSetUpProfile}
              className="inline-flex items-center gap-2 px-10 py-4 rounded-full font-semibold text-white text-sm bg-zinc-900 hover:bg-zinc-800 hover:scale-[1.02] transition-all"
              style={{ boxShadow: "0 1px 2px rgba(0,0,0,0.15), 0 4px 12px rgba(0,0,0,0.12), inset 0 1px 0 rgba(255,255,255,0.06)" }}
            >
              Try it on your ballot →
            </button>
          </div>
        </div>
      </section>

      {/* ── FEATURES ── */}
      <section className="bg-[#FDFCF9] -mx-10 px-6 md:px-12 py-24 border-t border-zinc-100">
        <div className="max-w-5xl mx-auto">
          <div className="mb-14 text-center">
            <div className="flex items-center justify-center gap-4 mb-3">
              <div className="h-px w-8 bg-zinc-300" />
              <span className="text-xs font-semibold uppercase tracking-[0.18em] text-zinc-400">What BillCheck does</span>
              <div className="h-px w-8 bg-zinc-300" />
            </div>
            <h2 className="text-3xl md:text-5xl font-black text-zinc-900 tracking-[-0.03em]" style={{ fontFamily: "var(--font-syne)" }}>
              Four checks.{" "}
              <span className="font-normal italic" style={{ fontFamily: "var(--font-newsreader)", color: "#2563EB" }}>
                one source of truth.
              </span>
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {FEATURES.map((f, i) => (
              <FeatureCard key={f.title} {...f} index={i} />
            ))}
          </div>
        </div>
      </section>

      {/* ── FOOTER ── */}
      <footer className="relative overflow-hidden bg-[#F2EFE9] -mx-10 border-t border-zinc-200 px-6 md:px-12 py-14 rounded-b-3xl">
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            backgroundImage: "radial-gradient(circle, rgba(0,0,0,0.05) 1px, transparent 1px)",
            backgroundSize: "20px 20px",
          }}
        />
        <div className="relative z-10 max-w-5xl mx-auto">
          <div className="flex flex-col md:flex-row items-center justify-between gap-6 mb-8 pb-8 border-b border-zinc-300/60">
            <span className="text-zinc-900 font-black tracking-[-0.03em] text-2xl" style={{ fontFamily: "var(--font-syne)" }}>
              billcheck<span className="text-blue-500">.</span>
            </span>
            <div className="flex gap-2 flex-wrap justify-center">
              {["housing", "education", "transportation", "environment", "public safety"].map((tag, i) => (
                <span
                  key={tag}
                  className={`px-3 py-1 rounded-full text-xs font-medium border ${
                    [
                      "bg-blue-50 text-blue-600 border-blue-200",
                      "bg-green-50 text-green-600 border-green-200",
                      "bg-yellow-50 text-yellow-600 border-yellow-200",
                      "bg-red-50 text-red-600 border-red-200",
                      "bg-violet-50 text-violet-600 border-violet-200",
                    ][i]
                  }`}
                >
                  {tag}
                </span>
              ))}
            </div>
            <button
              type="button"
              onClick={onSetUpProfile}
              className="px-6 py-2.5 rounded-full text-sm font-semibold bg-zinc-900 text-white hover:bg-zinc-700 transition-colors"
            >
              Start my ballot →
            </button>
          </div>
          <div className="flex flex-col md:flex-row items-center justify-between gap-2 text-center md:text-left">
            <p className="text-zinc-400 text-xs">Real bills from congress.gov, refreshed continuously.</p>
            <p className="text-zinc-400 text-xs max-w-sm">
              BillCheck doesn't endorse any candidate, party, or position — every summary is grounded in the bill's
              actual text.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
