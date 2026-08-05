from sqlmodel import Session, select

from app.core.config import Settings
from app.schemas.district import DistrictRead
from app.schemas.zip_centroid import ZipCentroid
from app.services.census_client import CensusGeocoderClient, parse_district
from app.services.zip_centroid_sync import sync_zip_centroids


class ZipCentroidNotFoundError(RuntimeError):
    def __init__(self, zip_code: str) -> None:
        super().__init__(
            f"ZIP code {zip_code!r} was not found in the Census Gazetteer data — "
            "it may not be a valid ZIP Code Tabulation Area."
        )


async def get_district_for_zip(
    zip_code: str,
    session: Session,
    settings: Settings,
    *,
    census_client: CensusGeocoderClient | None = None,
) -> DistrictRead:
    """Resolve a ZIP code to its real congressional district and state.

    Looks up the ZIP's centroid from the locally synced Census Gazetteer
    data (auto-syncing once, on first use, if the cache is completely
    empty), then resolves that real coordinate to a district live against
    the Census Geocoder.
    """
    centroid = session.get(ZipCentroid, zip_code)

    if centroid is None:
        any_row = session.exec(select(ZipCentroid).limit(1)).first()
        if any_row is None:
            await sync_zip_centroids(session, settings)
            centroid = session.get(ZipCentroid, zip_code)

    if centroid is None:
        raise ZipCentroidNotFoundError(zip_code)

    owns_client = census_client is None
    census_client = census_client or CensusGeocoderClient(settings)
    try:
        geographies = await census_client.get_geographies_for_coordinates(
            centroid.latitude, centroid.longitude
        )
    finally:
        if owns_client:
            await census_client.aclose()

    return parse_district(
        geographies, zip_code=zip_code, latitude=centroid.latitude, longitude=centroid.longitude
    )
