const US_STATES = [
  "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
  "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
  "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
  "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
  "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
];

interface BillFiltersProps {
  topics: string[];
  selectedTopic: string;
  selectedState: string;
  selectedDistrict: number | null;
  onTopicChange: (topic: string) => void;
  onStateChange: (state: string) => void;
  onClearDistrict: () => void;
}

export function BillFilters({
  topics,
  selectedTopic,
  selectedState,
  selectedDistrict,
  onTopicChange,
  onStateChange,
  onClearDistrict,
}: BillFiltersProps) {
  return (
    <div className="bill-filters">
      <label>
        Policy topic
        <select value={selectedTopic} onChange={(e) => onTopicChange(e.target.value)}>
          <option value="">All topics</option>
          {topics.map((topic) => (
            <option key={topic} value={topic}>
              {topic}
            </option>
          ))}
        </select>
      </label>

      <label>
        Sponsor state
        <select value={selectedState} onChange={(e) => onStateChange(e.target.value)}>
          <option value="">All states</option>
          {US_STATES.map((state) => (
            <option key={state} value={state}>
              {state}
            </option>
          ))}
        </select>
      </label>

      {selectedDistrict !== null && (
        <div className="bill-filters__district-badge">
          District {selectedDistrict}
          <button
            type="button"
            aria-label="Clear district filter"
            onClick={onClearDistrict}
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
}
