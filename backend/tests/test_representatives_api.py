def test_representatives_endpoint_returns_list_for_known_zip(client):
    response = client.get("/api/representatives?zip=90210")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    # Two Senators plus (at most) one House member for the district
    assert all(leg["chamber"] in ("sen", "rep") for leg in body)
    senators = [leg for leg in body if leg["chamber"] == "sen"]
    assert len(senators) <= 2


def test_representatives_requires_zip(client):
    response = client.get("/api/representatives")
    assert response.status_code == 422
