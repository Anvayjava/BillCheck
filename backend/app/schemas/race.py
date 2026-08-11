from pydantic import BaseModel


class Source(BaseModel):
    title: str
    url: str
    source_type: str
    accessed_date: str


class Candidate(BaseModel):
    name: str
    party: str
    bio: str
    photo_url: str = ""
    website: str = ""
    phone: str = ""
    email: str = ""
    social: dict[str, str] = {}
    top_priorities: list[str] = []
    budget_stance: dict[str, int] = {}
    platform_summary: str = ""
    experience: list[str] = []
    endorsements: list[str] = []
    sources: list[Source] = []


class Race(BaseModel):
    race_id: str
    position: str
    jurisdiction: str
    division_id: str = ""
    district: str = ""
    candidates: list[Candidate]


class Legislator(Candidate):
    """A currently-serving legislator — same fields as Candidate plus which
    chamber/district they hold, for grouping into Senators vs. Representative
    on the Representatives page."""

    chamber: str
    district: int | None = None
