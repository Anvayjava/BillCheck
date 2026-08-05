import { useEffect, useState } from "react";
import { fetchStats, type BillStats } from "../api/stats";

interface LandingPageProps {
  onBrowseBills: () => void;
  onSetUpProfile: () => void;
}

const FEATURES = [
  {
    title: "Real bills, straight from Congress",
    body: "Every bill is synced live from api.congress.gov — nothing hardcoded, nothing made up. Each card links back to the real page on congress.gov.",
  },
  {
    title: "Plain English, with receipts",
    body: "Each bill gets a short, plain-language summary generated from its actual text, citing the exact section it came from — so you can always check the source yourself.",
  },
  {
    title: "Localized to where you live",
    body: "Enter your ZIP code and we'll resolve your real congressional district using the Census Bureau's own data, then show you bills from your actual House rep and senators.",
  },
  {
    title: "Built to avoid fabrication",
    body: "Summaries are checked against the bill's real text before they're shown — if a citation or a dollar figure isn't actually in the bill, it gets rejected, not displayed.",
  },
];

const STEPS = [
  {
    title: "Set up your ballot",
    body: "Enter your ZIP code and a few basics about your situation — income range, filing status, student or loan status, topics you care about.",
  },
  {
    title: "We find your district",
    body: "Your ZIP is resolved to your real congressional district and delegation through the Census Bureau's own geocoder — no guessing.",
  },
  {
    title: "Bills get summarized",
    body: "Every bill is pulled live from congress.gov and reduced to a one- or two-sentence plain-English summary that cites the exact section it came from.",
  },
  {
    title: "You see what applies to you",
    body: "Bills from your delegation are surfaced first, and every summary links back to its source — so you're never taking our word for it.",
  },
];

export function LandingPage({ onBrowseBills, onSetUpProfile }: LandingPageProps) {
  const [stats, setStats] = useState<BillStats | null>(null);

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch(() => setStats(null));
  }, []);

  function scrollToHowItWorks() {
    document.getElementById("how-it-works")?.scrollIntoView({ behavior: "smooth" });
  }

  return (
    <div className="landing">
      <section className="landing__hero">
        <h1 className="landing__hero-title">
          Congress moves fast. <span className="site-header__logo-accent">Know what it means for you.</span>
        </h1>
        <p className="landing__hero-subtitle">
          BillCheck turns real bills from congress.gov into plain-language summaries you can
          actually verify — then shows you which ones come from your own district's delegation.
        </p>
        <div className="landing__hero-actions">
          <button type="button" className="landing__cta" onClick={onBrowseBills}>
            Browse bills
          </button>
          <button type="button" className="landing__cta landing__cta--secondary" onClick={onSetUpProfile}>
            Set up my ballot
          </button>
          <button type="button" className="landing__cta landing__cta--secondary" onClick={scrollToHowItWorks}>
            How it works ↓
          </button>
        </div>
      </section>

      {stats && (
        <section className="landing__stats">
          <div className="landing__stat">
            <span className="landing__stat-value">{stats.total_bills.toLocaleString()}</span>
            <span className="landing__stat-label">Bills tracked</span>
          </div>
          <div className="landing__stat">
            <span className="landing__stat-value">{stats.total_topics}</span>
            <span className="landing__stat-label">Policy topics</span>
          </div>
          <div className="landing__stat">
            <span className="landing__stat-value">{stats.total_states}</span>
            <span className="landing__stat-label">States represented</span>
          </div>
        </section>
      )}

      <section id="how-it-works" className="landing__how">
        <h2 className="landing__section-title">How it works</h2>
        <ol className="landing__steps">
          {STEPS.map((step, index) => (
            <li key={step.title} className="landing__step">
              <span className="landing__step-number">{String(index + 1).padStart(2, "0")}</span>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="landing__features">
        {FEATURES.map((feature) => (
          <div key={feature.title} className="landing__feature">
            <h2>{feature.title}</h2>
            <p>{feature.body}</p>
          </div>
        ))}
      </section>

      <section className="landing__banner">
        <p className="landing__banner-title">See how a real bill affects you, in one sentence.</p>
        <button type="button" className="landing__cta" onClick={onBrowseBills}>
          Explore bills now →
        </button>
      </section>
    </div>
  );
}
