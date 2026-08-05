import io
import zipfile

import httpx
import respx

GAZETTEER_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_zcta_national.zip"
GEOCODER_URL = "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"

SAMPLE_GAZETTEER_TEXT = (
    "GEOID\tALAND\tAWATER\tALAND_SQMI\tAWATER_SQMI\tINTPTLAT\tINTPTLONG\n"
    "94105\t1234567\t0\t0.477\t0.0\t37.789200\t-122.394500\n"
)

GEOCODER_RESPONSE = {
    "result": {
        "geographies": {
            "States": [{"STATE": "06", "STUSAB": "CA", "NAME": "California"}],
            "119th Congressional Districts": [
                {"GEOID": "0611", "CDSESSN": "119", "BASENAME": "11", "NAME": "Congressional District 11"}
            ],
        }
    }
}


def _gazetteer_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("2024_Gaz_zcta_national.txt", SAMPLE_GAZETTEER_TEXT)
    return buf.getvalue()


@respx.mock
def test_get_district_auto_syncs_and_resolves(client):
    respx.get(GAZETTEER_URL).mock(return_value=httpx.Response(200, content=_gazetteer_zip_bytes()))
    respx.get(GEOCODER_URL).mock(return_value=httpx.Response(200, json=GEOCODER_RESPONSE))

    response = client.get("/api/districts/94105")

    assert response.status_code == 200
    body = response.json()
    assert body["zip_code"] == "94105"
    assert body["state_abbr"] == "CA"
    assert body["district_number"] == "11"
    assert body["congress_session"] == "119"


@respx.mock
def test_get_district_returns_404_for_unknown_zip(client):
    respx.get(GAZETTEER_URL).mock(return_value=httpx.Response(200, content=_gazetteer_zip_bytes()))

    response = client.get("/api/districts/00000")

    assert response.status_code == 404


@respx.mock
def test_sync_endpoint_returns_synced_count(client):
    respx.get(GAZETTEER_URL).mock(return_value=httpx.Response(200, content=_gazetteer_zip_bytes()))

    response = client.post("/api/districts/sync")

    assert response.status_code == 200
    assert response.json() == {"synced": 1}
