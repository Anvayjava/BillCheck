import httpx
import respx

from app.core.config import Settings, get_settings
from app.schemas.bill import Bill


def _seed(session, **overrides):
    defaults = dict(
        id="119-hr-1",
        congress=119,
        bill_type="hr",
        number=1,
        title="Test Bill",
        policy_area="Health",
        sponsor_state="CA",
        sponsor_name="Rep. Test",
        latest_action_text="Referred.",
        latest_action_date="2026-01-01",
        introduced_date="2026-01-01",
        update_date="2026-01-02",
        congress_gov_url_cached="https://www.congress.gov/bill/119th-congress/house-bill/1",
    )
    defaults.update(overrides)
    bill = Bill(**defaults)
    session.add(bill)
    session.commit()
    return bill


def test_list_bills_empty_cache_returns_empty_list(client):
    response = client.get("/api/bills")
    assert response.status_code == 200
    assert response.json() == []


def test_list_bills_filters_by_topic(client, session):
    _seed(session, id="119-hr-1", policy_area="Health")
    _seed(session, id="119-hr-2", number=2, policy_area="Environment")

    response = client.get("/api/bills", params={"topic": "Health"})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["policy_area"] == "Health"
    assert body[0]["url"] == "https://www.congress.gov/bill/119th-congress/house-bill/1"


def test_list_bills_filters_by_state(client, session):
    _seed(session, id="119-hr-1", sponsor_state="CA")
    _seed(session, id="119-hr-2", number=2, sponsor_state="TX")

    response = client.get("/api/bills", params={"state": "tx"})

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["sponsor_state"] == "TX"


def test_list_bills_filters_by_state_and_district_matches_house_delegate(client, session):
    _seed(session, id="119-hr-1", sponsor_state="WA", sponsor_district=9)  # your rep
    _seed(session, id="119-hr-2", number=2, sponsor_state="WA", sponsor_district=7)  # other district
    _seed(
        session,
        id="119-s-1",
        bill_type="s",
        number=1,
        sponsor_state="WA",
        sponsor_district=None,
    )  # senator — represents whole state

    response = client.get("/api/bills", params={"state": "WA", "district": 9})

    assert response.status_code == 200
    ids = {b["id"] for b in response.json()}
    assert ids == {"119-hr-1", "119-s-1"}


def test_stats_returns_real_counts(client, session):
    _seed(session, id="119-hr-1", policy_area="Health", sponsor_state="CA")
    _seed(session, id="119-hr-2", number=2, policy_area="Environment", sponsor_state="CA")
    _seed(session, id="119-hr-3", number=3, policy_area="Health", sponsor_state="TX")

    response = client.get("/api/bills/stats")

    assert response.status_code == 200
    assert response.json() == {"total_bills": 3, "total_topics": 2, "total_states": 2}


def test_list_topics_returns_distinct_sorted_policy_areas(client, session):
    _seed(session, id="119-hr-1", policy_area="Health")
    _seed(session, id="119-hr-2", number=2, policy_area="Environment")
    _seed(session, id="119-hr-3", number=3, policy_area="Health")

    response = client.get("/api/bills/topics")

    assert response.status_code == 200
    assert response.json() == ["Environment", "Health"]


def test_bill_summary_returns_404_for_unknown_bill(client):
    response = client.get("/api/bills/does-not-exist/summary")
    assert response.status_code == 404


def test_bill_summary_returns_503_without_groq_key(client, session):
    _seed(session)
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        congress_api_key="fake", groq_api_key=None
    )

    response = client.get("/api/bills/119-hr-1/summary")

    client.app.dependency_overrides.pop(get_settings, None)

    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.json()["detail"]


@respx.mock
def test_bill_summary_returns_422_for_resolution_with_no_sections(client, session):
    _seed(
        session,
        id="119-hjres-4",
        bill_type="hjres",
        number=4,
        congress_gov_url_cached="https://www.congress.gov/bill/119th-congress/house-joint-resolution/4",
    )
    respx.get("https://api.congress.gov/v3/bill/119/hjres/4/text").mock(
        return_value=httpx.Response(
            200,
            json={
                "textVersions": [
                    {
                        "formats": [
                            {
                                "type": "Formatted Text",
                                "url": "https://www.congress.gov/119/bills/hjres4/BILLS-119hjres4ih.htm",
                            }
                        ]
                    }
                ]
            },
        )
    )
    respx.get("https://www.congress.gov/119/bills/hjres4/BILLS-119hjres4ih.htm").mock(
        return_value=httpx.Response(
            200,
            text="<html><body><pre>Resolved, That this is a joint resolution with no sections.</pre></body></html>",
        )
    )

    client.app.dependency_overrides[get_settings] = lambda: Settings(
        congress_api_key="fake", groq_api_key="fake"
    )
    try:
        response = client.get("/api/bills/119-hjres-4/summary")

        assert response.status_code == 422
        assert "no numbered sections" in response.json()["detail"]
    finally:
        client.app.dependency_overrides.pop(get_settings, None)


def test_bill_impact_returns_404_for_unknown_bill(client):
    response = client.get("/api/bills/does-not-exist/impact", params={"profile_id": "does-not-exist"})
    assert response.status_code == 404


def test_bill_impact_returns_404_for_unknown_profile(client, session):
    _seed(session)
    response = client.get("/api/bills/119-hr-1/impact", params={"profile_id": "does-not-exist"})
    assert response.status_code == 404


def test_sync_endpoint_returns_503_without_api_key(client):
    client.app.dependency_overrides[get_settings] = lambda: Settings(congress_api_key=None)

    response = client.post("/api/bills/sync")

    client.app.dependency_overrides.pop(get_settings, None)

    assert response.status_code == 503
    assert "CONGRESS_API_KEY" in response.json()["detail"]
