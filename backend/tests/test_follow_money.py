from app.services.follow_money import get_follow_money_for_state


def test_returns_ca_budget_breakdown():
    result = get_follow_money_for_state("CA")
    assert result.jurisdiction == "California County"
    categories = {c.category for c in result.current_breakdown}
    assert categories == {"housing", "education", "transportation", "public_safety", "environment"}


def test_unknown_state_falls_back_to_ca_defaults():
    result = get_follow_money_for_state("ZZ")
    assert result.jurisdiction == "California County"


def test_follow_money_endpoint_returns_200(client):
    response = client.get("/api/follow-the-money?zip=90210")
    assert response.status_code == 200
    assert response.json()["jurisdiction"]
