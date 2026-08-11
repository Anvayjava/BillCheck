from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.races import _resolve_state
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.follow_money import FollowMoneyResponse
from app.services.follow_money import get_follow_money_for_state

router = APIRouter(prefix="/api/follow-the-money", tags=["follow-the-money"])


@router.get("", response_model=FollowMoneyResponse)
async def follow_the_money(
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> FollowMoneyResponse:
    state = await _resolve_state(zip, session, settings)
    return get_follow_money_for_state(state)
