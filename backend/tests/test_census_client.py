import httpx
import pytest
import respx

from app.core.config import Settings
from app.services.census_client import (
    CensusGeocoderClient,
    DistrictNotFoundError,
    parse_district,
)

BASE_URL = "https://geocoding.geo.census.gov/geocoder"

# Hand-trimmed excerpt of a real Census Geocoder /geographies/coordinates
# response — used only to test our parsing.
GEOCODER_RESPONSE = {
    "result": {
        "geographies": {
            "States": [
                {
                    "STATE": "06",
                    "STUSAB": "CA",
                    "NAME": "California",
                }
            ],
            "119th Congressional Districts": [
                {
                    "GEOID": "0611",
                    "CDSESSN": "119",
                    "BASENAME": "11",
                    "NAME": "Congressional District 11",
                    "STATE": "06",
                }
            ],
        }
    }
}


@pytest.mark.asyncio
@respx.mock
async def test_get_geographies_for_coordinates_calls_expected_url():
    respx.get(f"{BASE_URL}/geographies/coordinates").mock(
        return_value=httpx.Response(200, json=GEOCODER_RESPONSE)
    )
    settings = Settings(congress_api_key="fake")

    async with CensusGeocoderClient(settings) as client:
        geographies = await client.get_geographies_for_coordinates(37.7892, -122.3945)

    assert "119th Congressional Districts" in geographies
    assert geographies["States"][0]["STUSAB"] == "CA"


def test_parse_district_extracts_state_and_district():
    result = parse_district(
        GEOCODER_RESPONSE["result"]["geographies"],
        zip_code="94105",
        latitude=37.7892,
        longitude=-122.3945,
    )

    assert result.zip_code == "94105"
    assert result.state_fips == "06"
    assert result.state_abbr == "CA"
    assert result.state_name == "California"
    assert result.congress_session == "119"
    assert result.district_number == "11"
    assert result.district_label == "Congressional District 11"


def test_parse_district_raises_when_no_district_layer():
    with pytest.raises(DistrictNotFoundError):
        parse_district({"States": [{"STATE": "06", "STUSAB": "CA", "NAME": "California"}]},
                        zip_code="00000", latitude=0.0, longitude=0.0)


def test_parse_district_raises_when_district_list_empty():
    geographies = {
        "States": [{"STATE": "06", "STUSAB": "CA", "NAME": "California"}],
        "119th Congressional Districts": [],
    }
    with pytest.raises(DistrictNotFoundError):
        parse_district(geographies, zip_code="00000", latitude=0.0, longitude=0.0)


def test_parse_district_raises_when_no_state_layer():
    geographies = {
        "119th Congressional Districts": [
            {"GEOID": "0611", "CDSESSN": "119", "BASENAME": "11", "NAME": "Congressional District 11"}
        ]
    }
    with pytest.raises(DistrictNotFoundError):
        parse_district(geographies, zip_code="00000", latitude=0.0, longitude=0.0)
