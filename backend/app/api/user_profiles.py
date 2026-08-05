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
        income_range=payload.income_range.value,
        filing_status=payload.filing_status.value,
        student_status=payload.student_status.value,
        loan_status=payload.loan_status.value,
        topic_interests_json=json.dumps(payload.topic_interests),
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
    profile.income_range = payload.income_range.value
    profile.filing_status = payload.filing_status.value
    profile.student_status = payload.student_status.value
    profile.loan_status = payload.loan_status.value
    profile.topic_interests_json = json.dumps(payload.topic_interests)
    profile.updated_at = datetime.now(UTC)

    session.add(profile)
    session.commit()
    session.refresh(profile)
    return to_read(profile)
