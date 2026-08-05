import httpx
import pytest
import respx
from sqlmodel import select

from app.core.config import Settings
from app.schemas.bill import Bill
from app.services.bill_sync import sync_bills
from app.services.congress_client import CongressGovClient

BASE_URL = "https://api.congress.gov/v3"


@pytest.mark.asyncio
@respx.mock
async def test_sync_bills_upserts_cache_with_policy_area_and_state(session):
    respx.get(f"{BASE_URL}/bill/119").mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "bills": [
                        {"congress": 119, "type": "HR", "number": 1234, "title": "Example Act"}
                    ]
                },
            ),
            httpx.Response(200, json={"bills": []}),
        ]
    )
    respx.get(f"{BASE_URL}/bill/119/hr/1234").mock(
        return_value=httpx.Response(
            200,
            json={
                "bill": {
                    "title": "Example Act",
                    "policyArea": {"name": "Health"},
                    "sponsors": [{"fullName": "Rep. Example", "state": "CA"}],
                    "latestAction": {"actionDate": "2026-01-05", "text": "Referred."},
                    "introducedDate": "2026-01-02",
                    "updateDate": "2026-01-05",
                }
            },
        )
    )

    settings = Settings(congress_api_key="fake-key")
    async with CongressGovClient(settings) as client:
        synced = await sync_bills(client, session, congress=119, max_bills=20)

    assert synced == 1
    bill = session.exec(select(Bill).where(Bill.id == "119-hr-1234")).one()
    assert bill.policy_area == "Health"
    assert bill.sponsor_state == "CA"
    assert bill.congress_gov_url_cached == "https://www.congress.gov/bill/119th-congress/house-bill/1234"


@pytest.mark.asyncio
@respx.mock
async def test_sync_bills_stops_when_no_more_pages(session):
    respx.get(f"{BASE_URL}/bill/119").mock(return_value=httpx.Response(200, json={"bills": []}))

    settings = Settings(congress_api_key="fake-key")
    async with CongressGovClient(settings) as client:
        synced = await sync_bills(client, session, congress=119, max_bills=20)

    assert synced == 0
