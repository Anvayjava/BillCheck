def test_races_endpoint_returns_list_for_known_zip(client):
    response = client.get("/api/races?zip=90210")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_race_detail_returns_404_for_unknown_race_id(client):
    response = client.get("/api/races/does-not-exist?zip=90210")
    assert response.status_code == 404
