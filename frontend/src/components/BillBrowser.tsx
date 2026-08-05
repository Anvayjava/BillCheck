import { useEffect, useState } from "react";
import { BILLS_PAGE_SIZE, fetchBills, fetchTopics } from "../api/bills";
import type { Bill } from "../types/bill";
import { BillCard } from "./BillCard";
import { BillFilters } from "./BillFilters";

interface BillBrowserProps {
  initialState?: string;
  initialDistrict?: number | null;
}

export function BillBrowser({ initialState = "", initialDistrict = null }: BillBrowserProps) {
  const [bills, setBills] = useState<Bill[]>([]);
  const [topics, setTopics] = useState<string[]>([]);
  const [selectedTopic, setSelectedTopic] = useState("");
  const [selectedState, setSelectedState] = useState(initialState);
  const [selectedDistrict, setSelectedDistrict] = useState<number | null>(initialDistrict);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchTopics()
      .then(setTopics)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchBills({
      topic: selectedTopic || undefined,
      state: selectedState || undefined,
      district: selectedDistrict ?? undefined,
    })
      .then((result) => {
        setBills(result);
        setHasMore(result.length === BILLS_PAGE_SIZE);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [selectedTopic, selectedState, selectedDistrict]);

  async function handleLoadMore() {
    setLoadingMore(true);
    try {
      const more = await fetchBills(
        {
          topic: selectedTopic || undefined,
          state: selectedState || undefined,
          district: selectedDistrict ?? undefined,
        },
        { offset: bills.length },
      );
      setBills((prev) => [...prev, ...more]);
      setHasMore(more.length === BILLS_PAGE_SIZE);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Unexpected error");
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <section className="bill-browser">
      <div className="bill-browser__header">
        <h2>Bill Browser</h2>
        <span className="bill-browser__count">
          {loading ? "—" : `Showing ${bills.length}${hasMore ? "+" : ""}`}
        </span>
      </div>

      <BillFilters
        topics={topics}
        selectedTopic={selectedTopic}
        selectedState={selectedState}
        selectedDistrict={selectedDistrict}
        onTopicChange={setSelectedTopic}
        onStateChange={setSelectedState}
        onClearDistrict={() => setSelectedDistrict(null)}
      />

      {error && (
        <div className="bill-browser__panel bill-browser__panel--error" role="alert">
          <span className="bill-browser__panel-icon">⚠️</span>
          <p>Couldn't load bills from the backend: {error}</p>
        </div>
      )}

      {!error && loading && (
        <div className="bill-browser__panel bill-browser__panel--loading">
          <span className="bill-browser__spinner" aria-hidden="true" />
          <p>Fetching from congress.gov…</p>
        </div>
      )}

      {!error && !loading && bills.length === 0 && (
        <div className="bill-browser__panel bill-browser__panel--empty">
          <span className="bill-browser__panel-icon">🗂️</span>
          <p>No bills here yet.</p>
          <p className="bill-browser__panel-sub">
            Run a sync (<code>POST /api/bills/sync</code>) against congress.gov to populate the
            cache.
          </p>
        </div>
      )}

      <div className="bill-browser__list">
        {bills.map((bill, index) => (
          <BillCard key={bill.id} bill={bill} index={index} />
        ))}
      </div>

      {!error && !loading && hasMore && (
        <div className="bill-browser__load-more">
          <button
            type="button"
            className="bill-summary__toggle"
            onClick={handleLoadMore}
            disabled={loadingMore}
          >
            {loadingMore ? "Loading…" : "Load more bills"}
          </button>
        </div>
      )}
    </section>
  );
}
