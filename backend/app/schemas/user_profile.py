import json
import re
import uuid
from datetime import UTC, datetime
from enum import Enum

from pydantic import field_validator
from sqlmodel import Field, SQLModel

ZIP_CODE_RE = re.compile(r"^\d{5}$")


class HousingStatus(str, Enum):
    renter = "renter"
    owner = "owner"
    other = "other"


class CommuteMethod(str, Enum):
    drive = "drive"
    transit = "transit"
    bike_walk = "bike_walk"
    wfh = "wfh"


class AgeBracket(str, Enum):
    under_25 = "under_25"
    age_25_34 = "25_34"
    age_35_49 = "35_49"
    age_50_64 = "50_64"
    age_65_plus = "65_plus"


class HouseholdIncomeBracket(str, Enum):
    under_50k = "under_50k"
    from_50k_to_100k = "50_100k"
    from_100k_to_200k = "100_200k"
    over_200k = "over_200k"


def _new_profile_id() -> str:
    return uuid.uuid4().hex


class UserProfile(SQLModel, table=True):
    """A saved user profile used to localize and personalize bill impact —
    ZIP maps to a district/state (step 4), the rest feeds the personalized
    impact estimate (step 5) and topic-following feed (step 6)."""

    id: str = Field(default_factory=_new_profile_id, primary_key=True)
    zip_code: str = Field(index=True)
    housing_status: str
    commute_method: str
    has_children: bool
    age_bracket: str
    household_income_bracket: str
    topic_interests_json: str = "[]"
    # Free-text, optional — asked first, before ZIP, as "tell us about
    # yourself." Fed to the impact estimator as extra context for relevance
    # and tone only; it's never a source of facts the model can cite (the
    # grounding rules in impact_estimator.py still require every claim to
    # come from the bill's actual text, not from what someone wrote here).
    about_me: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserProfileWrite(SQLModel):
    """Shared input schema for create and update."""

    zip_code: str
    housing_status: HousingStatus
    commute_method: CommuteMethod
    has_children: bool
    age_bracket: AgeBracket
    household_income_bracket: HouseholdIncomeBracket
    topic_interests: list[str] = []
    about_me: str = ""

    @field_validator("zip_code")
    @classmethod
    def validate_zip_code(cls, value: str) -> str:
        if not ZIP_CODE_RE.match(value):
            raise ValueError("zip_code must be exactly 5 digits")
        return value


class UserProfileRead(SQLModel):
    id: str
    zip_code: str
    housing_status: str
    commute_method: str
    has_children: bool
    age_bracket: str
    household_income_bracket: str
    topic_interests: list[str]
    about_me: str
    created_at: datetime
    updated_at: datetime


def to_read(profile: UserProfile) -> UserProfileRead:
    return UserProfileRead(
        id=profile.id,
        zip_code=profile.zip_code,
        housing_status=profile.housing_status,
        commute_method=profile.commute_method,
        has_children=profile.has_children,
        age_bracket=profile.age_bracket,
        household_income_bracket=profile.household_income_bracket,
        topic_interests=json.loads(profile.topic_interests_json),
        about_me=profile.about_me or "",
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )
