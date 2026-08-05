from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class BillSummary(SQLModel, table=True):
    """Cached plain-language summary generated from a bill's real text.

    Keyed by bill id + a hash of the source section text, so a new text
    version (e.g. an amended bill) invalidates the cache and triggers
    regeneration instead of serving a stale summary.
    """

    id: str = Field(primary_key=True)  # f"{bill_id}:{text_hash}"
    bill_id: str = Field(index=True)
    text_hash: str
    # Column name predates the short-summary format (was an itemized
    # points list) — kept as-is to avoid a migration; now holds
    # {"summary": str, "section_numbers": [str, ...]}.
    points_json: str
    disclaimer: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BillSummaryRead(SQLModel):
    bill_id: str
    summary: str
    section_numbers: list[str]
    disclaimer: str
    generated_at: datetime
