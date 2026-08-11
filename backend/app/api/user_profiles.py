import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.core.database import get_session
from app.schemas.user_profile import UserProfile, UserProfileRead, UserProfileWrite, to_read

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


@router.post("", response_model=UserProfileRead, status_code=status.HTTP_201_CREATED)
def create_profile(
    payload: UserProfileWrite,
    session: Session = Depends(get_session),
) -> UserProfileRead:
    profile = UserProfile(
        zip_code=payload.zip_code,
        housing_status=payload.housing_status.value,
        commute_method=payload.commute_method.value,
        has_children=payload.has_children,
        age_bracket=payload.age_bracket.value,
        household_income_bracket=payload.household_income_bracket.value,
        topic_interests_json=json.dumps(payload.topic_interests),
        about_me=payload.about_me or None,
    )
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return to_read(profile)


@router.get("/{profile_id}", response_model=UserProfileRead)
def get_profile(profile_id: str, session: Session = Depends(get_session)) -> UserProfileRead:
    profile = session.get(UserProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id!r} not found")
    return to_read(profile)


@router.put("/{profile_id}", response_model=UserProfileRead)
def update_profile(
    profile_id: str,
    payload: UserProfileWrite,
    session: Session = Depends(get_session),
) -> UserProfileRead:
    profile = session.get(UserProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id!r} not found")

    profile.zip_code = payload.zip_code
    profile.housing_status = payload.housing_status.value
    profile.commute_method = payload.commute_method.value
    profile.has_children = payload.has_children
    profile.age_bracket = payload.age_bracket.value
    profile.household_income_bracket = payload.household_income_bracket.value
    profile.topic_interests_json = json.dumps(payload.topic_interests)
    profile.about_me = payload.about_me or None
    profile.updated_at = datetime.now(UTC)

    session.add(profile)
    session.commit()
    session.refresh(profile)
    return to_read(profile)
