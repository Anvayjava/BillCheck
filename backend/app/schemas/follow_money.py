from pydantic import BaseModel


class BudgetCategory(BaseModel):
    category: str
    label: str
    current_pct: float
    current_usd: int


class CandidateBudgetPlan(BaseModel):
    candidate_name: str
    shifts: dict[str, float]


class FollowMoneyResponse(BaseModel):
    jurisdiction: str
    total_budget_usd: int
    current_breakdown: list[BudgetCategory]
    candidate_plans: list[CandidateBudgetPlan]
