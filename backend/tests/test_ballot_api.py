from sqlmodel import Session

from app.schemas.ballot_measure import BallotMeasure
from app.schemas.user_profile import UserProfile


def test_topics_endpoint_returns_seven_topics(client):
    response = client.get("/api/ballot/topics")
    assert response.status_code == 200
    assert len(response.json()) == 7


def test_measures_falls_back_to_sample_when_table_empty(client):
    response = client.get("/api/ballot/measures?zip=94601")
    assert response.status_code == 200
    body = response.json()
    assert len(body) > 0
    assert all("measure_id" in m for m in body)


def test_measures_returns_seeded_row_when_present(client, session: Session):
    session.add(
        BallotMeasure(
            id="ca-test-1",
            title="Test Measure",
            summary="A test measure summary.",
            full_text="SEC. 1. Test.",
            category="housing",
            state="CA",
        )
    )
    session.commit()

    response = client.get("/api/ballot/measures?zip=94601&topic=housing")

    assert response.status_code == 200
    body = response.json()
    assert any(m["measure_id"] == "ca-test-1" for m in body)


def test_explain_returns_404_for_unknown_profile(client, session: Session):
    session.add(
        BallotMeasure(
            id="ca-test-2",
            title="Test Measure 2",
            summary="A test measure summary.",
            full_text="SEC. 1. Test.",
            category="housing",
            state="CA",
        )
    )
    session.commit()

    response = client.post(
        "/api/ballot/explain",
        json={"measure_id": "ca-test-2", "profile_id": "does-not-exist"},
    )

    assert response.status_code == 404


def test_explain_returns_404_for_unknown_measure(client, session: Session):
    profile = UserProfile(
        zip_code="94601",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
    )
    session.add(profile)
    session.commit()

    response = client.post(
        "/api/ballot/explain",
        json={"measure_id": "does-not-exist", "profile_id": profile.id},
    )

    assert response.status_code == 404
