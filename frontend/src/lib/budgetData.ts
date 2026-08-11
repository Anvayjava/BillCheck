import budgetByState from "./budgetByState.json";

const COLORS: Record<string, string> = {
  education: "#4F86C6",
  housing: "#E8875A",
  transportation: "#6BAE75",
  public_safety: "#C47DBB",
  environment: "#5BB8C4",
  healthcare: "#E8C15A",
};

const LABELS: Record<string, string> = {
  education: "Education",
  housing: "Housing",
  transportation: "Transportation",
  public_safety: "Public Safety",
  environment: "Environment",
  healthcare: "Healthcare",
};

export interface BudgetSlice {
  id: string;
  label: string;
  amount: number;
  pct_change: number;
  color: string;
}

type BudgetByState = Record<string, Record<string, { amount: number; pct_change: number }>>;

export function getBudgetForState(stateAbbr: string): BudgetSlice[] {
  const data = budgetByState as BudgetByState;
  const state = data[stateAbbr] ?? data["CA"];
  return Object.entries(state).map(([id, d]) => ({
    id,
    label: LABELS[id] ?? id,
    amount: d.amount,
    pct_change: d.pct_change,
    color: COLORS[id] ?? "#999",
  }));
}
