from datetime import UTC, datetime

from sqlmodel import Field, SQLModel

# Maps congress.gov's short bill-type codes to the URL segment congress.gov
# uses on its public bill pages, e.g. https://www.congress.gov/bill/119th-congress/house-bill/1234
BILL_TYPE_URL_SLUGS = {
    "hr": "house-bill",
    "s": "senate-bill",
    "hjres": "house-joint-resolution",
    "sjres": "senate-joint-resolution",
    "hconres": "house-concurrent-resolution",
    "sconres": "senate-concurrent-resolution",
    "hres": "house-resolution",
    "sres": "senate-resolution",
}

# Bill types that originate in the House — used to decide whether a
# district filter applies (Representatives) or a bill is Senate-only
# (Senators represent the whole state, not a single district).
HOUSE_BILL_TYPES = {"hr", "hjres", "hconres", "hres"}


def congress_gov_url(congress: int, bill_type: str, number: int) -> str:
    slug = BILL_TYPE_URL_SLUGS.get(bill_type.lower(), bill_type.lower())
    return f"https://www.congress.gov/bill/{congress}th-congress/{slug}/{number}"


class Bill(SQLModel, table=True):
    """Local cache of bills synced from congress.gov.

    Exists because the congress.gov /bill list endpoint only supports
    filtering by congress/bill-type/date range, not by policy area or
    sponsor state — so topic/state filtering has to happen against a
    synced local copy rather than at request time against the live API.
    """

    id: str = Field(primary_key=True)  # f"{congress}-{bill_type}-{number}"
    congress: int
    bill_type: str
    number: int
    title: str
    policy_area: str | None = Field(default=None, index=True)
    sponsor_state: str | None = Field(default=None, index=True)
    # Only present for House sponsors — Senators represent a whole state,
    # not a district, so this is None for Senate-originated bills.
    sponsor_district: int | None = Field(default=None, index=True)
    sponsor_name: str | None = None
    latest_action_text: str | None = None
    latest_action_date: str | None = None
    introduced_date: str | None = None
    update_date: str | None = None
    congress_gov_url_cached: str
    synced_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BillRead(SQLModel):
    id: str
    congress: int
    bill_type: str
    number: int
    title: str
    policy_area: str | None
    sponsor_state: str | None
    sponsor_district: int | None
    sponsor_name: str | None
    latest_action_text: str | None
    latest_action_date: str | None
    introduced_date: str | None
    url: str
