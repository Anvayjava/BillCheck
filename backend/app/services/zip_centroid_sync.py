import io
import zipfile
from collections.abc import Iterator

import httpx
from sqlmodel import Session

from app.core.config import Settings
from app.schemas.zip_centroid import ZipCentroid


class ZipCentroidSyncError(RuntimeError):
    pass


def _parse_gazetteer_rows(raw_text: str) -> Iterator[tuple[str, float, float]]:
    """Gazetteer files are tab-delimited with a header row. We only need
    GEOID (the 5-digit ZCTA, i.e. ZIP) and the internal-point lat/lon."""
    lines = raw_text.splitlines()
    if not lines:
        return

    # The real file pads/whitespaces the last header column (e.g.
    # "INTPTLONG" followed by trailing spaces to a fixed width) — strip
    # every header name before matching.
    header = [name.strip() for name in lines[0].split("\t")]
    try:
        geoid_idx = header.index("GEOID")
        lat_idx = header.index("INTPTLAT")
        lon_idx = header.index("INTPTLONG")
    except ValueError as exc:
        raise ZipCentroidSyncError(f"unexpected Gazetteer file columns: {header}") from exc

    for line in lines[1:]:
        if not line.strip():
            continue
        fields = line.split("\t")
        zip_code = fields[geoid_idx].strip()
        try:
            latitude = float(fields[lat_idx].strip())
            longitude = float(fields[lon_idx].strip())
        except (IndexError, ValueError):
            continue
        yield zip_code, latitude, longitude


async def sync_zip_centroids(
    session: Session,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> int:
    """Download the Census Bureau's Gazetteer ZCTA file — real, official
    ZIP-code-area centroid coordinates — and upsert them into the local
    cache. Returns the number of ZIP codes synced.

    This exists because the Census Geocoder itself can't resolve a bare
    ZIP to a point (it's address-range based, confirmed empty results for
    ZIP-only lookups); we need a real coordinate to feed it.
    """
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=60.0)
    try:
        response = await client.get(settings.census_gazetteer_zcta_url)
        response.raise_for_status()
    finally:
        if owns_client:
            await client.aclose()

    try:
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            names = [name for name in archive.namelist() if name.endswith(".txt")]
            if not names:
                raise ZipCentroidSyncError("Gazetteer archive contained no .txt file")
            raw_text = archive.read(names[0]).decode("utf-8")
    except zipfile.BadZipFile as exc:
        raise ZipCentroidSyncError("Gazetteer download was not a valid zip file") from exc

    synced = 0
    for zip_code, latitude, longitude in _parse_gazetteer_rows(raw_text):
        session.merge(ZipCentroid(zip_code=zip_code, latitude=latitude, longitude=longitude))
        synced += 1
        if synced % 5000 == 0:
            session.commit()

    session.commit()
    return synced
