import { useEffect, useState } from "react";
import { fetchBillSummary } from "../api/bills";
import { ApiError } from "../api/http";
import { runLimited } from "../lib/concurrencyLimit";
import type { Bill, BillSummary } from "../types/bill";

interface BillSummaryPanelProps {
  bill: Bill;
}

type Status = "loading" | "loaded" | "error" | "not-applicable";

interface SummaryError {
  headline: string;
  detail: string | null;
}

function toSummaryError(error: unknown): SummaryError {
  if (error instanceof ApiError) {
    if (error.status === 503) {
      return {
        headline: "The summarizer is temporarily unavailable.",
        detail: error.message,
      };
    }
    if (error.status === 404) {
      return { headline: "This bill's text isn't available yet.", detail: null };
    }
    return { headline: "Couldn't generate a summary right now.", detail: error.message };
  }
  return {
    headline: "Couldn't generate a summary right now.",
    detail: error instanceof Error ? error.message : null,
  };
}

export function BillSummaryPanel({ bill }: BillSummaryPanelProps) {
  const [status, setStatus] = useState<Status>("loading");
  const [summary, setSummary] = useState<BillSummary | null>(null);
  const [summaryError, setSummaryError] = useState<SummaryError | null>(null);

  async function loadSummary() {
    setStatus("loading");
    setSummaryError(null);
    try {
      const result = await runLimited(() => fetchBillSummary(bill.id));
      setSummary(result);
      setStatus("loaded");
    } catch (error: unknown) {
      // 422 = permanent (e.g. a resolution with no numbered sections) —
      // distinct from a transient failure, so no "try again" and no scary
      // "unavailable" wording that implies it might work on retry.
      if (error instanceof ApiError && error.status === 422) {
        setStatus("not-applicable");
        return;
      }
      setSummaryError(toSummaryError(error));
      setStatus("error");
    }
  }

  useEffect(() => {
    void loadSummary();
    // Re-fetch only if the bill itself changes, not on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bill.id]);

  return (
    <div className="bill-summary">
      {status === "loading" && (
        <p className="bill-summary__inline bill-summary__inline--loading">
          <span className="bill-browser__spinner" aria-hidden="true" />
          Summarizing…
        </p>
      )}

      {status === "not-applicable" && (
        <p className="bill-summary__inline bill-summary__inline--muted">
          No numbered sections to summarize — common for resolutions.
        </p>
      )}

      {status === "error" && summaryError && (
        <p className="bill-summary__inline bill-summary__inline--error">
          {summaryError.headline}
          <button type="button" className="bill-summary__retry" onClick={loadSummary}>
            Try again
          </button>
        </p>
      )}

      {status === "loaded" && summary && (
        <p className="bill-summary__inline">
          {summary.summary}
          {summary.section_numbers.length > 0 && (
            <span className="bill-summary__citation">
              {" "}
              (Sec. {summary.section_numbers.join(", ")})
            </span>
          )}
        </p>
      )}
    </div>
  );
}
