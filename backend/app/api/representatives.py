from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.race import Legislator
from app.services.civic_legislators import get_legislators_for_state
from app.services.district_lookup import ZipCentroidNotFoundError, get_district_for_zip

router = APIRouter(prefix="/api/representatives", tags=["representatives"])


@router.get("", response_model=list[Legislator])
async def list_representatives(
    zip: str = Query(...),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[Legislator]:
    """Your two Senators plus your one House Representative — real data
    (photo, party, bio, contact, social) from civic_legislators, filtered
    to the ZIP's actual congressional district rather than the whole
    state's delegation."""
    try:
        district = await get_district_for_zip(zip, session, settings)
    except ZipCentroidNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        legislators = get_legislators_for_state(district.state_abbr)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not load representative data: {exc}") from exc

    district_number = int(district.district_number)
    return [
        leg
        for leg in legislators
        if leg["chamber"] == "sen" or leg.get("district") == district_number
    ]
