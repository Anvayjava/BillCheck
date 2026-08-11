import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { postBallotExplain } from "../api/ballot";
import { getStoredProfileId } from "../api/userProfile";
import { Badge } from "./ui/badge";
import { Card, CardContent } from "./ui/card";
import { Progress } from "./ui/progress";
import { Sheet, SheetContent, SheetTrigger } from "./ui/sheet";
import type { Citation, ExplainResponse } from "../types/ballot";

interface BallotMeasureDetailProps {
  measureId: string;
  onBack: () => void;
}

function formatDollar(n: number): string {
  const sign = n >= 0 ? "+" : "-";
  return `${sign}$${Math.abs(Math.round(n)).toLocaleString()}/yr`;
}

function CitationRow({ citation }: { citation: Citation }) {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <button type="button" className="text-left w-full p-3 border rounded-md hover:bg-secondary/50 mb-2">
          <p className="text-sm">{citation.plain_translation}</p>
          <Progress value={citation.relevance_score * 100} className="h-1 mt-2" />
        </button>
      </SheetTrigger>
      <SheetContent>
        <h3 className="font-semibold mb-3">Source text</h3>
        <pre className="text-xs bg-secondary/50 p-3 rounded-md whitespace-pre-wrap mb-4">{citation.chunk_text}</pre>
        <p className="text-sm mb-4">{citation.plain_translation}</p>
        {citation.source_url && (
          <a href={citation.source_url} target="_blank" rel="noreferrer" className="text-sm underline">
            View full source →
          </a>
        )}
      </SheetContent>
    </Sheet>
  );
}

export function BallotMeasureDetail({ measureId, onBack }: BallotMeasureDetailProps) {
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const profileId = getStoredProfileId();
    if (!profileId) {
      setError('Set up your profile first ("My ballot" tab) to see a personalized explanation.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    postBallotExplain(measureId, profileId)
      .then(setExplanation)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load explanation"))
      .finally(() => setLoading(false));
  }, [measureId]);

  return (
    <div className="ballot-scope">
      <button type="button" onClick={onBack} className="text-sm mb-4 underline">
        ← Back to measures
      </button>

      {loading && <p className="text-sm opacity-60">Generating your personalized explanation…</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}

      {explanation && (
        <>
          <h1 className="text-2xl font-bold mb-1">{explanation.measure_title}</h1>
          <Badge className="mb-4">Confidence: {Math.round(explanation.confidence_score * 100)}%</Badge>

          <Card className="mb-4">
            <CardContent className="p-5">
              <p className="mb-3">{explanation.plain_english_summary}</p>
              <p className="text-sm font-medium">{explanation.personal_impact_statement}</p>
            </CardContent>
          </Card>

          <h2 className="text-lg font-semibold mb-2">Sources</h2>
          <div className="mb-6">
            {explanation.citations.map((citation) => (
              <CitationRow key={citation.chunk_id} citation={citation} />
            ))}
          </div>

          <h2 className="text-lg font-semibold mb-2">Budget impact</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={explanation.budget_shifts}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip formatter={(value) => formatDollar(Number(value))} />
                <Bar dataKey="personal_annual_usd" fill="#8b7fd6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  );
}
