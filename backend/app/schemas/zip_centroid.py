from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class ZipCentroid(SQLModel, table=True):
    """A ZIP Code Tabulation Area's centroid coordinates, from the Census
    Bureau's Gazetteer file. The Census Geocoder can't resolve a bare ZIP
    to a point (it's address-range based), so this gives us a real,
    Census-sourced point to feed into the Geocoder's coordinates lookup."""

    zip_code: str = Field(primary_key=True)
    latitude: float
    longitude: float
    synced_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
