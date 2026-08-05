from typing import Any

import httpx

from app.core.config import Settings
from app.schemas.district import DistrictRead


class CensusAPIError(RuntimeError):
    pass


class DistrictNotFoundError(CensusAPIError):
    def __init__(self, latitude: float, longitude: float) -> None:
        super().__init__(
            f"No congressional district found for coordinates ({latitude}, {longitude})"
        )


class CensusGeocoderClient:
    """Thin async wrapper around the Census Bureau Geocoder's coordinates
    lookup — resolves a real lat/lon to its real congressional district
    and state, live at request time. Nothing here is cached or fabricated;
    the coordinate itself comes from the synced Gazetteer data."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(
            base_url=settings.census_geocoder_base_url, timeout=30.0
        )
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> "CensusGeocoderClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def get_geographies_for_coordinates(
        self, latitude: float, longitude: float
    ) -> dict[str, Any]:
        """GET /geographies/coordinates — returns the raw `geographies`
        dict keyed by layer name (e.g. "119th Congressional Districts",
        "States")."""
        response = await self._client.get(
            "/geographies/coordinates",
            params={
                "x": longitude,
                "y": latitude,
                "benchmark": "Public_AR_Current",
                "vintage": "Current_Current",
                "format": "json",
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["result"]["geographies"]


def parse_district(
    geographies: dict[str, Any], *, zip_code: str, latitude: float, longitude: float
) -> DistrictRead:
    cd_layer_name = next((name for name in geographies if "Congressional Districts" in name), None)
    cd_entries = geographies.get(cd_layer_name) if cd_layer_name else None
    state_entries = geographies.get("States")

    if not cd_entries or not state_entries:
        raise DistrictNotFoundError(latitude, longitude)

    cd = cd_entries[0]
    state = state_entries[0]

    return DistrictRead(
        zip_code=zip_code,
        state_fips=state["STATE"],
        state_abbr=state["STUSAB"],
        state_name=state["NAME"],
        congress_session=cd["CDSESSN"],
        district_number=cd["BASENAME"],
        district_label=cd["NAME"],
    )
