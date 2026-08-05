import { useEffect, useState } from "react";
import { fetchBillImpact } from "../api/bills";
import { ApiError } from "../api/http";
import { getStoredProfileId } from "../api/userProfile";
import { runLimited } from "../lib/concurrencyLimit";
import type { Bill, BillImpactEstimate } from "../types/bill";

interface HouseholdImpactPanelProps {
  bill: Bill;
}

type Status = "idle" | "loading" | "loaded" | "not-applicable" | "error";

// Same pattern the backend uses to ground dollar figures — only ever
// surfaces an amount that's verbatim in the model's grounded reasoning,
// never a computed or invented one.
const DOLLAR_AMOUNT_RE = /\$\s?[\d,]+(?:\.\d+)?/;

function firstDollarAmount(points: BillImpactEstimate["points"]): string | null {
  for (const point of points) {
    const match = point.reasoning.match(DOLLAR_AMOUNT_RE);
    if (match) return match[0];
  }
  return null;
}

export function HouseholdImpactPanel({ bill }: HouseholdImpactPanelProps) {
  const [status, setStatus] = useState<Status>("idle");
  const [estimate, setEstimate] = useState<BillImpactEstimate | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const profileId = getStoredProfileId();
    if (!profileId) {
      setStatus("idle");
      return;
    }

    let cancelled = false;
    setStatus("loading");
    setExpanded(false);

    runLimited(() => fetchBillImpact(bill.id, profileId))
      .then((result) => {
        if (cancelled) return;
        setEstimate(result);
        setStatus(result.applies && result.points.length > 0 ? "loaded" : "not-applicable");
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setErrorMessage(error instanceof ApiError ? error.message : "Unexpected error");
        setStatus("error");
      });

    return () => {
      cancelled = true;
    };
  }, [bill.id]);

  if (status === "idle") return null;

  if (status === "loading") {
    return (
      <p className="impact-panel impact-panel--loading">
        <span className="bill-browser__spinner" aria-hidden="true" />
        Checking how this could affect your salary and finances…
      </p>
    );
  }

  if (status === "error") {
    return (
      <p className="impact-panel impact-panel--error">
        Couldn't check the impact on your finances.
        {errorMessage ? ` ${errorMessage}` : ""}
      </p>
    );
  }

  if (status === "not-applicable" || !estimate) {
    return (
      <p className="impact-panel impact-panel--muted">
        If this bill passes, nothing in it plausibly affects your salary or finances, based on
        your ballot profile.
      </p>
    );
  }

  const amount = firstDollarAmount(estimate.points);
  const [firstPoint, ...restPoints] = estimate.points;

  return (
    <div className="impact-panel">
      <div className="impact-panel__header">
        <span className="impact-panel__eyebrow">If this becomes law</span>
        {amount && <span className="impact-panel__amount">{amount} mentioned in this bill</span>}
      </div>

      <p className="impact-panel__section-label">What it means for your salary &amp; finances</p>

      {firstPoint && (
        <p className="impact-panel__reasoning">
          {firstPoint.reasoning}{" "}
          <span className="bill-summary__citation">(Sec. {firstPoint.section_number})</span>
        </p>
      )}

      <button
        type="button"
        className="impact-panel__toggle"
        onClick={() => setExpanded((e) => !e)}
      >
        {expanded ? "Hide full analysis ↑" : "View full analysis ↓"}
      </button>

      {expanded && (
        <div className="impact-panel__more">
          {restPoints.map((point) => (
            <p key={point.section_number} className="impact-panel__reasoning">
              {point.reasoning}{" "}
              <span className="bill-summary__citation">(Sec. {point.section_number})</span>
            </p>
          ))}
          <p className="impact-panel__disclaimer">{estimate.disclaimer}</p>
        </div>
      )}
    </div>
  );
}
