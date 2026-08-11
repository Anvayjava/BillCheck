from datetime import UTC, datetime

from pydantic import BaseModel
from sqlmodel import Field, SQLModel


class Topic(BaseModel):
    id: str
    label: str
    icon: str


TOPICS: list[Topic] = [
    Topic(id="healthcare", label="Healthcare", icon="heart"),
    Topic(id="education", label="Education", icon="book"),
    Topic(id="housing", label="Housing & Rent", icon="home"),
    Topic(id="transportation", label="Transportation", icon="car"),
    Topic(id="environment", label="Environment & Energy", icon="leaf"),
    Topic(id="public_safety", label="Public Safety", icon="shield"),
    Topic(id="economy", label="Jobs & Economy", icon="briefcase"),
]

CATEGORY_IMPACT: dict[str, float] = {
    "healthcare": -120.0,
    "education": -85.0,
    "housing": -200.0,
    "transportation": -60.0,
    "environment": -45.0,
    "public_safety": -70.0,
    "economy": 150.0,
    "other": 0.0,
}


class Measure(BaseModel):
    measure_id: str
    title: str
    summary: str
    category: str
    personal_annual_usd: float


class BallotMeasure(SQLModel, table=True):
    """System of record for ballot measures ingested from OpenStates —
    used for listing/filtering. Full text lives here too (needed by
    /explain); embeddings of its chunks live in Pinecone under the same
    id, for semantic retrieval."""

    id: str = Field(primary_key=True)  # e.g. "ca-ab-1234-2025"
    title: str
    summary: str
    full_text: str
    category: str
    state: str = Field(index=True)
    jurisdiction: str = Field(default="state")  # "state" | "federal"
    source_url: str = ""
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
