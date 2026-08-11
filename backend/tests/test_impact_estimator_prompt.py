from datetime import UTC, datetime

from app.schemas.user_profile import UserProfileRead
from app.services.impact_estimator import _profile_to_prompt


def _profile(**overrides) -> UserProfileRead:
    defaults = dict(
        id="p1",
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=True,
        age_bracket="25_34",
        household_income_bracket="50_100k",
        topic_interests=["Housing"],
        about_me="",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    defaults.update(overrides)
    return UserProfileRead(**defaults)


def test_prompt_includes_housing_and_commute_and_children():
    text = _profile_to_prompt(_profile())
    assert "renter" in text.lower()
    assert "transit" in text.lower()
    assert "has children: true" in text.lower() or "children: yes" in text.lower()


def test_prompt_no_longer_references_filing_or_loan_status():
    text = _profile_to_prompt(_profile())
    assert "filing status" not in text.lower()
    assert "student loan" not in text.lower()
