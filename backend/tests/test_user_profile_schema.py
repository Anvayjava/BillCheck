from app.schemas.user_profile import UserProfile, UserProfileWrite, to_read


def test_user_profile_write_accepts_candid_field_set():
    write = UserProfileWrite(
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
        topic_interests=["Health"],
        about_me="",
    )
    assert write.housing_status.value == "renter"
    assert write.household_income_bracket.value == "50_100k"


def test_user_profile_write_rejects_unknown_housing_status():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        UserProfileWrite(
            zip_code="94105",
            housing_status="not_a_real_status",
            commute_method="transit",
            has_children=False,
            age_bracket="25_34",
            household_income_bracket="50_100k",
        )


def test_to_read_round_trips_new_fields():
    profile = UserProfile(
        zip_code="94105",
        housing_status="owner",
        commute_method="drive",
        has_children=True,
        age_bracket="35_49",
        household_income_bracket="100_200k",
        topic_interests_json="[\"Housing\"]",
    )
    read = to_read(profile)
    assert read.housing_status == "owner"
    assert read.has_children is True
    assert read.topic_interests == ["Housing"]
