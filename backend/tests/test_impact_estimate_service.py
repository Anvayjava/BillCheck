import json

import httpx
import pytest
import respx

from app.schemas.bill import Bill
from app.schemas.impact_estimate import BillImpactEstimate
from app.schemas.user_profile import UserProfile
from app.services.bill_fetch import BillNotFoundError, text_hash
from app.services.bill_text import parse_bill_sections
from app.services.impact_estimate_service import (
    ProfileNotFoundError,
    get_or_create_impact_estimate,
)
from app.services.impact_estimator import ImpactEstimateResult, ImpactPoint

TEXT_VERSIONS = [
    {
        "type": "Introduced in House",
        "formats": [
            {"type": "Formatted Text", "url": "https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm"},
        ],
    }
]

SAMPLE_HTML = """
<html><body><pre>
SEC. 1. SHORT TITLE.

This Act may be cited as the "Example Act".

SEC. 2. INCOME THRESHOLD ADJUSTMENT.

the income threshold shall be increased by $500 for each qualifying dependent.
</pre></body></html>
"""


class _FakeCongressClient:
    def __init__(self, text_versions):
        self._text_versions = text_versions

    async def get_bill_text_versions(self, congress, bill_type, number):
        return self._text_versions


class _FakeEstimator:
    def __init__(self, result):
        self._result = result
        self.call_count = 0

    async def estimate(self, sections, profile):
        self.call_count += 1
        return self._result


def _seed_bill(session) -> Bill:
    bill = Bill(
        id="119-hr-1",
        congress=119,
        bill_type="hr",
        number=1,
        title="Test Bill",
        congress_gov_url_cached="https://www.congress.gov/bill/119th-congress/house-bill/1",
    )
    session.add(bill)
    session.commit()
    return bill


def _seed_profile(session) -> UserProfile:
    profile = UserProfile(
        id="profile-1",
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
        topic_interests_json="[]",
    )
    session.add(profile)
    session.commit()
    return profile


@pytest.mark.asyncio
async def test_raises_bill_not_found_for_unknown_bill(session, test_settings):
    with pytest.raises(BillNotFoundError):
        await get_or_create_impact_estimate("nope", "profile-1", session, test_settings)


@pytest.mark.asyncio
async def test_raises_profile_not_found_for_unknown_profile(session, test_settings):
    _seed_bill(session)
    with pytest.raises(ProfileNotFoundError):
        await get_or_create_impact_estimate("119-hr-1", "nope", session, test_settings)


@pytest.mark.asyncio
@respx.mock
async def test_generates_estimate_and_serves_cache_on_second_call(session, test_settings):
    _seed_bill(session)
    _seed_profile(session)
    respx.get("https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm").mock(
        return_value=httpx.Response(200, text=SAMPLE_HTML)
    )

    fake_congress = _FakeCongressClient(TEXT_VERSIONS)
    result = ImpactEstimateResult(
        applies=True,
        points=[
            ImpactPoint(
                reasoning="Raises the income threshold by $500 per dependent, which applies "
                "since you have federal student loans.",
                section_number="2",
            )
        ],
    )
    fake_estimator = _FakeEstimator(result)

    async with httpx.AsyncClient() as text_client:
        estimate = await get_or_create_impact_estimate(
            "119-hr-1",
            "profile-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client,
            estimator=fake_estimator,
        )

    assert estimate.bill_id == "119-hr-1"
    assert estimate.profile_id == "profile-1"
    assert estimate.applies is True
    assert len(estimate.points) == 1
    assert estimate.points[0].section_number == "2"
    assert "not official CBO/JCT" in estimate.disclaimer
    assert fake_estimator.call_count == 1

    async with httpx.AsyncClient() as text_client2:
        estimate2 = await get_or_create_impact_estimate(
            "119-hr-1",
            "profile-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client2,
            estimator=fake_estimator,
        )

    assert estimate2.points[0].reasoning == estimate.points[0].reasoning
    assert fake_estimator.call_count == 1  # unchanged — served from cache


@pytest.mark.asyncio
@respx.mock
async def test_stale_incompatible_cache_row_is_treated_as_a_miss(session, test_settings):
    _seed_bill(session)
    _seed_profile(session)
    respx.get("https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm").mock(
        return_value=httpx.Response(200, text=SAMPLE_HTML)
    )

    sections = parse_bill_sections(SAMPLE_HTML)
    cache_id = f"119-hr-1:profile-1:{text_hash(sections)}"
    session.add(
        BillImpactEstimate(
            id=cache_id,
            bill_id="119-hr-1",
            profile_id="profile-1",
            text_hash=cache_id.rsplit(":", 1)[1],
            result_json=json.dumps({"not": "the expected shape"}),
            disclaimer="old disclaimer",
        )
    )
    session.commit()

    fake_congress = _FakeCongressClient(TEXT_VERSIONS)
    fake_estimator = _FakeEstimator(
        ImpactEstimateResult(
            applies=False,
            points=[],
        )
    )

    async with httpx.AsyncClient() as text_client:
        estimate = await get_or_create_impact_estimate(
            "119-hr-1",
            "profile-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client,
            estimator=fake_estimator,
        )

    assert estimate.applies is False
    assert fake_estimator.call_count == 1
