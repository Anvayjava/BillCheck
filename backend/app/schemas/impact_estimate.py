from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class BillImpactEstimate(SQLModel, table=True):
    """Cached personalized impact estimate for a (bill, profile) pair,
    grounded strictly in the bill's real section text (see
    app.services.impact_estimator). Keyed by bill id + profile id + a hash
    of the source section text, so either an amended bill or an edited
    profile invalidates the cache and triggers regeneration."""

    id: str = Field(primary_key=True)  # f"{bill_id}:{profile_id}:{text_hash}"
    bill_id: str = Field(index=True)
    profile_id: str = Field(index=True)
    text_hash: str
    result_json: str  # {"applies": bool, "points": [{"reasoning": str, "section_number": str}, ...]}
    disclaimer: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ImpactPointRead(SQLModel):
    reasoning: str
    section_number: str


class BillImpactEstimateRead(SQLModel):
    bill_id: str
    profile_id: str
    applies: bool
    points: list[ImpactPointRead]
    disclaimer: str
    generated_at: datetime
