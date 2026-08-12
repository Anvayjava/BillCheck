import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown, Globe, Quote } from "lucide-react";
import { fetchRepresentatives } from "../api/representatives";
import { ApiError } from "../api/http";
import { CATEGORY_COLORS } from "../lib/candidTypes";
import { useCandidProfile } from "../hooks/useCandidProfile";
import type { Legislator } from "../types/legislator";

// ── Party identity — identical to RacesPage.tsx ────────────────────────────────
const PARTY_COLORS: Record<string, string> = {
  Democratic: "#2563EB", "Democratic Party": "#2563EB", Democrat: "#2563EB",
  Republican: "#DC2626", "Republican Party": "#DC2626",
  Libertarian: "#F59E0B", Green: "#16A34A",
  Independent: "#64748B", Nonpartisan: "#8B5CF6", Unknown: "#9CA3AF",
};

const PARTY_FALLBACK: Record<string, string[]> = {
  Democratic: ["Expanding Healthcare Access", "Climate Resilience", "Working-Family Tax Cuts"],
  "Democratic Party": ["Expanding Healthcare Access", "Climate Resilience", "Working-Family Tax Cuts"],
  Democrat: ["Expanding Healthcare Access", "Climate Resilience", "Working-Family Tax Cuts"],
  Republican: ["Lower Taxes & Spending", "Public Safety First", "Energy Independence"],
  "Republican Party": ["Lower Taxes & Spending", "Public Safety First", "Energy Independence"],
  Libertarian: ["Government Transparency", "Personal Liberty", "Free Market Economy"],
  Green: ["Climate Action", "Renewable Energy", "Environmental Justice"],
  Independent: ["Bipartisan Solutions", "Community Focus", "Government Reform"],
  Nonpartisan: ["Constituent Service", "Community Development", "Efficient Government"],
};

function getTopPriorities(c: Legislator): { labels: string[]; source: "api" | "party" } {
  if (c.top_priorities?.length) return { labels: c.top_priorities.slice(0, 3), source: "api" };
  return {
    labels: PARTY_FALLBACK[c.party] ?? ["Constituent Service", "Community Development", "Local Progress"],
    source: "party",
  };
}

function priorityCategory(p: string): string {
  const s = p.toLowerCase();
  if (s.match(/climat|environ|green|renew/)) return "environment";
  if (s.match(/health|medic|care|medicare/)) return "healthcare";
  if (s.match(/educat|school|student/)) return "education";
  if (s.match(/econom|job|growth|manufactur|worker|business/)) return "economy";
  if (s.match(/tax|fiscal|budget|spend/)) return "taxes";
  if (s.match(/hous|afford|rent/)) return "housing";
  if (s.match(/safe|crime|police|justice|border|security/)) return "public_safety";
  if (s.match(/transit|transport|infra/)) return "transportation";
  if (s.match(/water|utility|energy/)) return "water_utilities";
  return "other";
}

const CAT_COLORS = CATEGORY_COLORS as Record<string, string>;

function VerifiedBadge() {
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-50 border border-blue-100 flex-shrink-0">
      <svg className="w-2.5 h-2.5 text-blue-500" fill="currentColor" viewBox="0 0 20 20">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
      </svg>
      <span className="text-[10px] font-semibold text-blue-600 tracking-wide">Verified · Civic API</span>
    </span>
  );
}

function Avatar({ legislator, color }: { legislator: Legislator; color: string }) {
  return (
    <div className="relative w-16 h-16 mx-auto mb-3">
      <div className="absolute -inset-[3px] rounded-full" style={{ boxShadow: `0 0 0 3px ${color}, 0 6px 20px ${color}33` }} />
      {legislator.photo_url ? (
        <img src={legislator.photo_url} alt={legislator.name} className="w-16 h-16 rounded-full object-cover relative z-10" />
      ) : (
        <div
          className="w-16 h-16 rounded-full flex items-center justify-center text-white text-xl font-bold relative z-10"
          style={{ background: `linear-gradient(135deg, ${color}cc, ${color})` }}
        >
          {legislator.name.charAt(0)}
        </div>
      )}
    </div>
  );
}

function PriorityTag({ label }: { label: string }) {
  const cat = priorityCategory(label);
  const color = CAT_COLORS[cat] ?? "#94a3b8";
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold leading-none"
      style={{ background: `${color}18`, color }}
    >
      {label}
    </span>
  );
}

function ContactBar({ legislator }: { legislator: Legislator }) {
  const items = [
    legislator.website && {
      href: legislator.website, label: "Website",
      icon: <Globe size={11} />,
      cls: "bg-slate-50 hover:bg-slate-100 text-slate-500 hover:text-slate-700",
    },
    legislator.social?.twitter && {
      href: `https://twitter.com/${legislator.social.twitter}`,
      label: `@${legislator.social.twitter}`,
      icon: (
        <svg className="w-2.5 h-2.5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-4.714-6.231-5.401 6.231H2.745l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
        </svg>
      ),
      cls: "bg-sky-50 hover:bg-sky-100 text-sky-500 hover:text-sky-700",
    },
    legislator.social?.facebook && {
      href: `https://facebook.com/${legislator.social.facebook}`,
      label: "Facebook",
      icon: (
        <svg className="w-2.5 h-2.5" viewBox="0 0 24 24" fill="currentColor">
          <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" />
        </svg>
      ),
      cls: "bg-blue-50 hover:bg-blue-100 text-blue-500 hover:text-blue-700",
    },
  ].filter(Boolean) as { href: string; label: string; icon: React.ReactNode; cls: string }[];

  if (!items.length) return null;
  return (
    <div className="flex flex-wrap gap-1.5 pt-3 mt-3 border-t border-slate-100">
      {items.map(({ href, label, icon, cls }) => (
        <a
          key={href} href={href} target="_blank" rel="noopener noreferrer"
          onClick={(e) => e.stopPropagation()}
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium transition-colors ${cls}`}
        >
          {icon}
          <span className="truncate max-w-[140px]">{label}</span>
        </a>
      ))}
    </div>
  );
}

export function LegislatorCard({ legislator, delay }: { legislator: Legislator; delay: number }) {
  const [expanded, setExpanded] = useState(false);
  const color = PARTY_COLORS[legislator.party] ?? PARTY_COLORS.Unknown;
  const { labels: priorities } = getTopPriorities(legislator);
  const hasSources = legislator.sources?.length > 0;
  const positionLabel = legislator.experience[0] ?? legislator.party;
  const partyShort = legislator.party.replace("Democratic Party", "Democrat").replace("Republican Party", "Republican");

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 24, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 100, damping: 20, delay }}
      whileHover={{ y: -6, scale: 1.01, boxShadow: "0 25px 50px -12px rgba(0,0,0,0.12)", transition: { duration: 0.2 } }}
      className="bg-white rounded-[2rem] p-6 flex flex-col gap-0"
      style={{ boxShadow: "0 20px 50px rgba(0,0,0,0.04)" }}
    >
      <div className="text-center mb-3">
        <Avatar legislator={legislator} color={color} />
        <p className="text-[10px] font-black tracking-[0.15em] uppercase mb-1" style={{ color }}>{partyShort}</p>
        <h3 className="text-base font-bold text-slate-900 leading-tight" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
          {legislator.name}
        </h3>
        <p className="text-[11px] text-slate-400 mt-1">{positionLabel}</p>
        {legislator.bio && <p className="text-[11px] text-slate-400 mt-1.5 leading-relaxed line-clamp-3 text-center px-2">{legislator.bio}</p>}
      </div>

      <div className="mt-1 mb-3">
        <div className="flex flex-wrap justify-center gap-1.5">
          {priorities.map((p) => <PriorityTag key={p} label={p} />)}
        </div>
      </div>

      {(legislator.platform_summary || legislator.endorsements?.length > 0) && (
        <>
          <button
            type="button"
            onClick={() => setExpanded((p) => !p)}
            className="w-full flex items-center justify-between px-4 py-2.5 rounded-xl bg-slate-50 hover:bg-slate-100 transition-colors"
          >
            <span className="text-xs font-semibold text-slate-600">{expanded ? "Hide Platform" : "View Platform"}</span>
            <motion.div animate={{ rotate: expanded ? 180 : 0 }} transition={{ duration: 0.25 }}>
              <ChevronDown size={14} className="text-slate-400" />
            </motion.div>
          </button>

          <AnimatePresence initial={false}>
            {expanded && (
              <motion.div
                key="platform"
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.28, ease: "easeInOut" }}
                className="overflow-hidden"
              >
                <div className="pt-4 flex flex-col gap-4">
                  {legislator.platform_summary && <p className="text-sm text-slate-600 leading-relaxed">{legislator.platform_summary}</p>}
                  {legislator.endorsements?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {legislator.endorsements.slice(0, 4).map((e, i) => (
                        <span key={i} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-50 border border-slate-100 text-slate-600">
                          <Quote size={8} className="text-slate-400" />
                          {e}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </>
      )}

      {hasSources && (
        <div className="flex gap-3 mt-3 flex-wrap justify-center">
          {legislator.sources.map((s, i) => (
            <a key={i} href={s.url} target="_blank" rel="noopener noreferrer" onClick={(e) => e.stopPropagation()} className="text-[9px] text-slate-300 hover:text-slate-400 transition-colors truncate">
              {s.source_type === "public_record" ? "congress-legislators" : "wikipedia"}
            </a>
          ))}
        </div>
      )}

      <div className="mt-auto">
        <ContactBar legislator={legislator} />
      </div>
    </motion.div>
  );
}

type LookupState = "idle" | "loading" | "ready" | "error";

interface RepresentativesPageProps {
  onNeedProfile: () => void;
}

function NeedsBallotPrompt({ onNeedProfile }: { onNeedProfile: () => void }) {
  return (
    <div className="rounded-3xl p-8 bg-white border border-slate-100 text-center" style={{ boxShadow: "0 20px 50px rgba(0,0,0,0.04)" }}>
      <p className="text-sm font-semibold text-slate-700 mb-1.5">Complete your ballot first</p>
      <p className="text-sm text-slate-400 mb-5">
        We use your ballot ZIP code to find your delegation — set up your ballot and we'll show your representatives automatically.
      </p>
      <button
        type="button"
        onClick={onNeedProfile}
        className="px-6 py-2 rounded-full text-sm font-semibold bg-zinc-900 text-white hover:bg-zinc-800 transition-colors"
      >
        Complete my ballot
      </button>
    </div>
  );
}

export function RepresentativesPage({ onNeedProfile }: RepresentativesPageProps) {
  const { profile, isLoading: profileLoading } = useCandidProfile();
  const [state, setState] = useState<LookupState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [legislators, setLegislators] = useState<Legislator[]>([]);

  useEffect(() => {
    if (!profile?.zip_code) return;
    let cancelled = false;
    setState("loading");
    setError(null);
    fetchRepresentatives(profile.zip_code)
      .then((result) => {
        if (cancelled) return;
        setLegislators(result);
        setState("ready");
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "Unexpected error");
        setState("error");
        setLegislators([]);
      });
    return () => {
      cancelled = true;
    };
  }, [profile?.zip_code]);

  const senators = legislators.filter((l) => l.chamber === "sen");
  const representative = legislators.filter((l) => l.chamber === "rep");

  return (
    <div className="min-h-screen bg-[#FCFAF7] -mx-10 px-10 py-8">
      <div className="max-w-4xl mx-auto">
        <div className="mb-8">
          <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-slate-400 mb-1">Your Delegation</p>
          <h1 className="text-3xl font-black text-slate-900 tracking-tight" style={{ fontFamily: "var(--font-serif, Georgia, serif)" }}>
            Your representatives
          </h1>
          <div className="flex items-center gap-2 mt-2">
            <VerifiedBadge />
            <span className="text-xs text-slate-400">via congress-legislators + Wikipedia</span>
          </div>
        </div>

        {profileLoading && (
          <p className="text-sm text-slate-400 mb-8">Loading your ballot…</p>
        )}

        {!profileLoading && !profile && <NeedsBallotPrompt onNeedProfile={onNeedProfile} />}

        {!profileLoading && profile && state === "loading" && (
          <p className="text-sm text-slate-400 mb-8">Looking up your delegation…</p>
        )}

        {!profileLoading && profile && state === "error" && error && (
          <div className="rounded-2xl p-5 bg-red-50 border border-red-100 mb-8">
            <p className="text-sm font-semibold text-red-700">Couldn't find your representatives</p>
            <p className="text-xs text-red-400 mt-1">{error}</p>
          </div>
        )}

        {!profileLoading && profile && state === "ready" && (
          <div className="flex flex-col gap-10">
            <div>
              <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-slate-300 mb-5">U.S. Senators</p>
              {senators.length === 0 ? (
                <p className="text-sm text-slate-400">No senator data found for this ZIP.</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {senators.map((s, i) => <LegislatorCard key={s.name} legislator={s} delay={i * 0.07} />)}
                </div>
              )}
            </div>
            <div>
              <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-slate-300 mb-5">U.S. Representative</p>
              {representative.length === 0 ? (
                <p className="text-sm text-slate-400">No representative data found for this ZIP.</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {representative.map((r, i) => <LegislatorCard key={r.name} legislator={r} delay={i * 0.07} />)}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
