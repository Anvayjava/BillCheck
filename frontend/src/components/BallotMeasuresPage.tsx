import { useEffect, useState } from "react";
import { fetchBallotMeasures, fetchBallotTopics } from "../api/ballot";
import { Badge } from "./ui/badge";
import { Card, CardContent } from "./ui/card";
import type { Measure, Topic } from "../types/ballot";

interface BallotMeasuresPageProps {
  onSelectMeasure: (measureId: string) => void;
}

export function BallotMeasuresPage({ onSelectMeasure }: BallotMeasuresPageProps) {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<string | undefined>(undefined);
  const [measures, setMeasures] = useState<Measure[]>([]);
  const [zip, setZip] = useState("94601");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchBallotTopics().then(setTopics).catch(() => setTopics([]));
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchBallotMeasures(zip, selectedTopic)
      .then(setMeasures)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load measures"))
      .finally(() => setLoading(false));
  }, [zip, selectedTopic]);

  return (
    <div className="ballot-scope">
      <h1 className="text-3xl font-bold mb-2">Ballot Measures</h1>
      <p className="text-sm mb-6 opacity-70">Legislation relevant to your ZIP code, in plain English.</p>

      <div className="flex gap-3 mb-4 flex-wrap items-center">
        <input
          value={zip}
          onChange={(e) => setZip(e.target.value)}
          placeholder="ZIP code"
          className="border rounded-md px-3 py-2 text-sm w-32"
          maxLength={5}
        />
        <button
          type="button"
          onClick={() => setSelectedTopic(undefined)}
          className={`text-xs px-3 py-1.5 rounded-full border ${selectedTopic === undefined ? "bg-primary text-primary-foreground" : ""}`}
        >
          All
        </button>
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            onClick={() => setSelectedTopic(topic.id)}
            className={`text-xs px-3 py-1.5 rounded-full border ballot-category-${topic.id} ${selectedTopic === topic.id ? "bg-primary text-primary-foreground" : ""}`}
          >
            {topic.label}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm opacity-60">Loading measures…</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        {measures.map((measure) => (
          <Card
            key={measure.measure_id}
            className={`cursor-pointer hover:shadow-md transition-shadow ballot-category-${measure.category}`}
            onClick={() => onSelectMeasure(measure.measure_id)}
          >
            <CardContent className="p-5">
              <Badge className="mb-2">{measure.category.replace("_", " ")}</Badge>
              <h3 className="font-semibold text-lg mb-1">{measure.title}</h3>
              <p className="text-sm opacity-70 line-clamp-3">{measure.summary}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
