import json
import re
import uuid
from datetime import UTC, datetime
from enum import Enum

from pydantic import field_validator
from sqlmodel import Field, SQLModel

ZIP_CODE_RE = re.compile(r"^\d{5}$")


class FilingStatus(str, Enum):
    single = "single"
    married_filing_jointly = "married_filing_jointly"
    married_filing_separately = "married_filing_separately"
    head_of_household = "head_of_household"


class IncomeRange(str, Enum):
    under_25k = "under_25k"
    from_25k_to_50k = "25k_to_50k"
    from_50k_to_75k = "50k_to_75k"
    from_75k_to_100k = "75k_to_100k"
    from_100k_to_150k = "100k_to_150k"
    from_150k_to_250k = "150k_to_250k"
    over_250k = "over_250k"


class StudentStatus(str, Enum):
    not_a_student = "not_a_student"
    part_time_student = "part_time_student"
    full_time_student = "full_time_student"


class LoanStatus(str, Enum):
    no_loans = "no_loans"
    federal_loans = "federal_loans"
    private_loans = "private_loans"
    federal_and_private_loans = "federal_and_private_loans"


def _new_profile_id() -> str:
    return uuid.uuid4().hex


class UserProfile(SQLModel, table=True):
    """A saved user profile used to localize and personalize bill impact —
    ZIP maps to a district/state (step 4), the rest feeds the personalized
    impact estimate (step 5) and topic-following feed (step 6)."""

    id: str = Field(default_factory=_new_profile_id, primary_key=True)
    zip_code: str = Field(index=True)
    income_range: str
    filing_status: str
    student_status: str
    loan_status: str
    topic_interests_json: str = "[]"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserProfileWrite(SQLModel):
    """Shared input schema for create and update."""

    zip_code: str
    income_range: IncomeRange
    filing_status: FilingStatus
    student_status: StudentStatus
    loan_status: LoanStatus
    topic_interests: list[str] = []

    @field_validator("zip_code")
    @classmethod
    def validate_zip_code(cls, value: str) -> str:
        if not ZIP_CODE_RE.match(value):
            raise ValueError("zip_code must be exactly 5 digits")
        return value


class UserProfileRead(SQLModel):
    id: str
    zip_code: str
    income_range: str
    filing_status: str
    student_status: str
    loan_status: str
    topic_interests: list[str]
    created_at: datetime
    updated_at: datetime


def to_read(profile: UserProfile) -> UserProfileRead:
    return UserProfileRead(
        id=profile.id,
        zip_code=profile.zip_code,
        income_range=profile.income_range,
        filing_status=profile.filing_status,
        student_status=profile.student_status,
        loan_status=profile.loan_status,
        topic_interests=json.loads(profile.topic_interests_json),
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )
