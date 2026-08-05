import httpx
import pytest
import respx

from app.core.config import Settings
from app.services.congress_client import (
    CongressAPIError,
    CongressAPIKeyMissingError,
    CongressGovClient,
)

BASE_URL = "https://api.congress.gov/v3"

# Fixtures below are hand-trimmed excerpts of real congress.gov v3 response
# shapes (per their public docs), used only to test our parsing — never
# served to the app outside of this test file.
LIST_BILLS_RESPONSE = {
    "bills": [
        {
            "congress": 119,
            "type": "HR",
            "number": 1234,
            "title": "Example Act",
            "originChamber": "House",
            "updateDate": "2026-01-05",
            "url": f"{BASE_URL}/bill/119/hr/1234",
            "latestAction": {"actionDate": "2026-01-05", "text": "Referred to committee."},
        }
    ]
}

BILL_DETAIL_RESPONSE = {
    "bill": {
        "congress": 119,
        "type": "HR",
        "number": 1234,
        "title": "Example Act",
        "introducedDate": "2026-01-02",
        "updateDate": "2026-01-05",
        "policyArea": {"name": "Health"},
        "sponsors": [
            {"bioguideId": "X000001", "fullName": "Rep. Example", "state": "CA", "party": "D"}
        ],
        "latestAction": {"actionDate": "2026-01-05", "text": "Referred to committee."},
    }
}


def test_raises_when_api_key_missing():
    settings = Settings(congress_api_key=None)
    with pytest.raises(CongressAPIKeyMissingError):
        CongressGovClient(settings)


@pytest.mark.asyncio
@respx.mock
async def test_list_bills_parses_response():
    respx.get(f"{BASE_URL}/bill/119").mock(
        return_value=httpx.Response(200, json=LIST_BILLS_RESPONSE)
    )
    settings = Settings(congress_api_key="fake-key")
    async with CongressGovClient(settings) as client:
        bills = await client.list_bills(119, offset=0, limit=20)

    assert len(bills) == 1
    assert bills[0]["number"] == 1234
    assert bills[0]["type"] == "HR"


@pytest.mark.asyncio
@respx.mock
async def test_get_bill_detail_parses_sponsor_and_policy_area():
    respx.get(f"{BASE_URL}/bill/119/hr/1234").mock(
        return_value=httpx.Response(200, json=BILL_DETAIL_RESPONSE)
    )
    settings = Settings(congress_api_key="fake-key")
    async with CongressGovClient(settings) as client:
        detail = await client.get_bill_detail(119, "hr", 1234)

    assert detail["policyArea"]["name"] == "Health"
    assert detail["sponsors"][0]["state"] == "CA"


@pytest.mark.asyncio
@respx.mock
async def test_invalid_api_key_raises_clear_error():
    respx.get(f"{BASE_URL}/bill/119").mock(return_value=httpx.Response(403, json={}))
    settings = Settings(congress_api_key="bad-key")
    async with CongressGovClient(settings) as client:
        with pytest.raises(CongressAPIError, match="rejected the request"):
            await client.list_bills(119)
