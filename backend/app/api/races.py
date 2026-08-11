from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.race import Race
from app.services.civic_legislators import build_races_for_state
from app.services.district_lookup import ZipCentroidNotFoundError, get_district_for_zip

router = APIRouter(prefix="/api/races", tags=["races"])


async def _resolve_state(zip: str, session: Session, settings: Settings) -> str:
    try:
        district = await get_district_for_zip(zip, session, settings)
        return district.state_abbr
    except ZipCentroidNotFoundError:
        return "CA"


@router.get("", response_model=list[Race])
async def list_races(
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[Race]:
    state = await _resolve_state(zip, session, settings)
    try:
        return build_races_for_state(state)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not load race data: {exc}") from exc


@router.get("/{race_id}", response_model=Race)
async def get_race(
    race_id: str,
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Race:
    state = await _resolve_state(zip, session, settings)
    for race in build_races_for_state(state):
        if race["race_id"] == race_id:
            return race
    raise HTTPException(status_code=404, detail=f"Race {race_id!r} not found")
