from pydantic import BaseModel


class VoterContext(BaseModel):
    """The subset of voter context Candid's RAG prompts need that
    billcheck's UserProfile doesn't collect. Passed directly on the
    explain request instead of extending UserProfile, to avoid a
    schema migration for two optional personalization fields."""

    housing_status: str = "other"  # "renter" | "owner" | "other"
    has_children: bool = False


class ExplainRequest(BaseModel):
    measure_id: str
    profile_id: str
    voter_context: VoterContext = VoterContext()
    # Optional override — when set, personalizes budget impact for this ZIP's
    # state instead of the measure's own state. Used by Comparison Mode to
    # show the same measure's impact from two different locations.
    zip: str | None = None


class Citation(BaseModel):
    chunk_id: str
    chunk_text: str
    source_url: str
    plain_translation: str
    relevance_score: float


class BudgetShift(BaseModel):
    category: str
    delta_pct: float
    delta_usd: float
    personal_annual_usd: float


class ExplainResponse(BaseModel):
    measure_id: str
    measure_title: str
    plain_english_summary: str
    personal_impact_statement: str
    citations: list[Citation]
    budget_shifts: list[BudgetShift]
    confidence_score: float
