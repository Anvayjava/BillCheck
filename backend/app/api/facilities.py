from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.facility import NearbyFacilitiesRead
from app.services.facility_lookup import (
    FacilityLookupError,
    UnknownTopicError,
    ZipCentroidMissingError,
    find_nearby_facilities,
)

router = APIRouter(prefix="/api/facilities", tags=["facilities"])


@router.get("", response_model=NearbyFacilitiesRead)
async def get_nearby_facilities(
    zip_code: str,
    topics: list[str] = Query(default=["healthcare"]),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> NearbyFacilitiesRead:
    """Real, named places near a ZIP code for one or more topics
    (healthcare, environment, economy, other), sourced live from
    OpenStreetMap — for the map view where someone picks the topics they
    care about and sees what's actually nearby."""
    try:
        return await find_nearby_facilities(zip_code, topics, session, settings)
    except UnknownTopicError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ZipCentroidMissingError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FacilityLookupError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
