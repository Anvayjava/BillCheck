VALID_PROFILE = {
    "zip_code": "94105",
    "housing_status": "renter",
    "commute_method": "transit",
    "has_children": False,
    "age_bracket": "25_34",
    "household_income_bracket": "50_100k",
    "topic_interests": ["Health", "Environment"],
}


def test_create_profile_returns_id_and_echoes_fields(client):
    response = client.post("/api/profiles", json=VALID_PROFILE)

    assert response.status_code == 201
    body = response.json()
    assert body["id"]
    assert body["zip_code"] == "94105"
    assert body["housing_status"] == "renter"
    assert body["commute_method"] == "transit"
    assert body["has_children"] is False
    assert body["age_bracket"] == "25_34"
    assert body["household_income_bracket"] == "50_100k"
    assert body["topic_interests"] == ["Health", "Environment"]
    assert body["created_at"]
    assert body["updated_at"]


def test_create_profile_rejects_invalid_zip_code(client):
    response = client.post("/api/profiles", json={**VALID_PROFILE, "zip_code": "abc"})
    assert response.status_code == 422


def test_create_profile_rejects_invalid_housing_status(client):
    response = client.post("/api/profiles", json={**VALID_PROFILE, "housing_status": "not_a_real_status"})
    assert response.status_code == 422


def test_create_profile_defaults_topic_interests_to_empty_list(client):
    payload = {k: v for k, v in VALID_PROFILE.items() if k != "topic_interests"}
    response = client.post("/api/profiles", json=payload)

    assert response.status_code == 201
    assert response.json()["topic_interests"] == []


def test_get_profile_returns_saved_profile(client):
    created = client.post("/api/profiles", json=VALID_PROFILE).json()

    response = client.get(f"/api/profiles/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_profile_returns_404_for_unknown_id(client):
    response = client.get("/api/profiles/does-not-exist")
    assert response.status_code == 404


def test_update_profile_replaces_fields(client):
    created = client.post("/api/profiles", json=VALID_PROFILE).json()

    updated_payload = {
        **VALID_PROFILE,
        "zip_code": "10001",
        "topic_interests": ["Transportation and Public Works"],
    }
    response = client.put(f"/api/profiles/{created['id']}", json=updated_payload)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["zip_code"] == "10001"
    assert body["topic_interests"] == ["Transportation and Public Works"]

    refetched = client.get(f"/api/profiles/{created['id']}").json()
    assert refetched["zip_code"] == "10001"


def test_update_profile_returns_404_for_unknown_id(client):
    response = client.put("/api/profiles/does-not-exist", json=VALID_PROFILE)
    assert response.status_code == 404
