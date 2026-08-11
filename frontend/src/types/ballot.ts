export interface Topic {
  id: string;
  label: string;
  icon: string;
}

export interface Measure {
  measure_id: string;
  title: string;
  summary: string;
  category: string;
  personal_annual_usd: number;
}

export interface VoterContext {
  housing_status: "renter" | "owner" | "other";
  has_children: boolean;
}

export interface Citation {
  chunk_id: string;
  chunk_text: string;
  source_url: string;
  plain_translation: string;
  relevance_score: number;
}

export interface BudgetShift {
  category: string;
  delta_pct: number;
  delta_usd: number;
  personal_annual_usd: number;
}

export interface ExplainResponse {
  measure_id: string;
  measure_title: string;
  plain_english_summary: string;
  personal_impact_statement: string;
  citations: Citation[];
  budget_shifts: BudgetShift[];
  confidence_score: number;
}
