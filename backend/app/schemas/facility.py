from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class FacilityCache(SQLModel, table=True):
    """Cached Overpass (OpenStreetMap) results for one (ZIP, topic) pair.

    Overpass's free public instance rate-limits and times out on repeated
    or heavy queries — querying live on every pageview isn't viable. So
    each (zip, topic) combination is queried once, ever, and cached here;
    every request after the first is served from the database, same
    pattern as ZipCentroid/BillSummary/BillImpactEstimate elsewhere in
    this app. Distance isn't cached since it's cheap to recompute and
    depends on nothing that changes.
    """

    id: str = Field(primary_key=True)  # f"{zip_code}:{topic}"
    zip_code: str = Field(index=True)
    topic: str = Field(index=True)
    facilities_json: str  # [{"name": str, "category": str, "latitude": float, "longitude": float}, ...]
    synced_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class FacilityRead(SQLModel):
    name: str
    category: str
    topic: str
    latitude: float
    longitude: float
    distance_km: float


class NearbyFacilitiesRead(SQLModel):
    zip_code: str
    center_latitude: float
    center_longitude: float
    facilities: list[FacilityRead]
