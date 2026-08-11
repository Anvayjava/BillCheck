export type CategoryType =
  | "housing"
  | "education"
  | "transportation"
  | "public_safety"
  | "environment"
  | "healthcare"
  | "economy"
  | "other";

// Paper & Pastels — muted enough to feel stationery-like, saturated enough for text legibility
export const CATEGORY_COLORS: Record<CategoryType, string> = {
  housing: "#7C6FD4",
  education: "#C2955A",
  transportation: "#5BA89F",
  public_safety: "#C9706C",
  environment: "#6AAB74",
  healthcare: "#5B9BC4",
  economy: "#B8944A",
  other: "#94a3b8",
};

export interface FollowMoneyBudgetCategory {
  category: string;
  label: string;
  current_pct: number;
  current_usd: number;
}

export interface FollowMoneyCandidatePlan {
  candidate_name: string;
  shifts: Record<string, number>;
}

export interface FollowMoneyResponse {
  jurisdiction: string;
  total_budget_usd: number;
  current_breakdown: FollowMoneyBudgetCategory[];
  candidate_plans: FollowMoneyCandidatePlan[];
}
