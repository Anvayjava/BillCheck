from app.services.civic_legislators import _budget_stance, build_races_for_state, get_legislators_for_state

FIXTURE_LEGISLATORS = [
    {
        "id": {"bioguide": "T000001"},
        "name": {"first": "Jane", "last": "Testsen"},
        "terms": [
            {
                "state": "CA",
                "party": "Democrat",
                "type": "sen",
                "url": "https://example.com/jane",
                "phone": "202-555-0100",
                "contact_form": "https://example.com/jane/contact",
            }
        ],
    },
    {
        "id": {"bioguide": "T000002"},
        "name": {"first": "Bob", "last": "Testman"},
        "terms": [{"state": "CA", "party": "Republican", "type": "rep", "district": 5, "url": "https://example.com/bob"}],
    },
    {
        "id": {"bioguide": "T000003"},
        "name": {"first": "Amy", "last": "Otherstate"},
        "terms": [{"state": "NY", "party": "Democrat", "type": "sen"}],
    },
]


def _no_bio(name: str) -> str:
    return ""


def test_filters_legislators_by_state():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    names = {leg["name"] for leg in result}
    assert names == {"Jane Testsen", "Bob Testman"}


def test_maps_party_democrat_to_democratic():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    jane = next(leg for leg in result if leg["name"] == "Jane Testsen")
    assert jane["party"] == "Democratic"


def test_senate_position_label():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    jane = next(leg for leg in result if leg["name"] == "Jane Testsen")
    assert jane["experience"] == ["U.S. Senator — CA"]


def test_house_position_label_includes_district():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    bob = next(leg for leg in result if leg["name"] == "Bob Testman")
    assert bob["experience"] == ["U.S. Representative — CA District 5"]


def test_budget_stance_is_deterministic():
    s1 = _budget_stance("Democratic", "T000001")
    s2 = _budget_stance("Democratic", "T000001")
    assert s1 == s2


def test_budget_stance_stays_within_variation_bounds():
    from app.services.civic_legislators import _PARTY_STANCES

    stance = _budget_stance("Democratic", "T000001")
    base = _PARTY_STANCES["Democratic"]
    for category, value in base.items():
        assert abs(stance[category] - value) <= 5


def test_budget_stance_varies_between_legislators_of_same_party():
    s1 = _budget_stance("Democratic", "T000001")
    s2 = _budget_stance("Democratic", "T000099")
    assert s1 != s2


def test_build_races_groups_senate_into_one_race_and_house_per_district():
    races = build_races_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    race_ids = {r["race_id"] for r in races}
    assert race_ids == {"us-senate-ca", "us-house-ca-5"}
    senate_race = next(r for r in races if r["race_id"] == "us-senate-ca")
    assert len(senate_race["candidates"]) == 1
