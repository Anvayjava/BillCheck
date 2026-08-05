from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.district import DistrictRead
from app.services.census_client import CensusAPIError
from app.services.district_lookup import ZipCentroidNotFoundError, get_district_for_zip
from app.services.zip_centroid_sync import ZipCentroidSyncError, sync_zip_centroids

router = APIRouter(prefix="/api/districts", tags=["districts"])


@router.get("/{zip_code}", response_model=DistrictRead)
async def get_district(
    zip_code: str,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> DistrictRead:
    """Resolve a ZIP code to its real congressional district and state,
    using the Census Bureau's Gazetteer (for the ZIP's centroid) and
    Geocoder (for the live district lookup) — no fabricated mapping."""
    try:
        return await get_district_for_zip(zip_code, session, settings)
    except ZipCentroidNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (CensusAPIError, ZipCentroidSyncError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/sync")
async def trigger_zip_centroid_sync(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, int]:
    """Refresh the local ZIP-centroid cache from the Census Bureau's
    Gazetteer file. Runs automatically on first district lookup if the
    cache is empty; this exists for an explicit manual refresh."""
    try:
        synced = await sync_zip_centroids(session, settings)
    except ZipCentroidSyncError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"synced": synced}
