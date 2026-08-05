import io
import zipfile

import httpx
import pytest
import respx
from sqlmodel import select

from app.schemas.zip_centroid import ZipCentroid
from app.services.zip_centroid_sync import ZipCentroidSyncError, sync_zip_centroids

GAZETTEER_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_zcta_national.zip"

# Hand-trimmed excerpt of the real Gazetteer file's tab-delimited shape —
# used only to test our parsing, never served to the app outside this file.
# The real file pads the last header column with trailing spaces to a
# fixed width — reproduced here since it broke parsing once already.
SAMPLE_GAZETTEER_TEXT = (
    "GEOID\tALAND\tAWATER\tALAND_SQMI\tAWATER_SQMI\tINTPTLAT\tINTPTLONG" + " " * 25 + "\n"
    "94105\t1234567\t0\t0.477\t0.0\t37.789200\t-122.394500" + " " * 25 + "\n"
    "10001\t7654321\t0\t2.960\t0.0\t40.750742\t-73.997330" + " " * 25 + "\n"
    "\n"  # trailing blank line, as real files have
)


def _zip_bytes(text: str, filename: str = "2024_Gaz_zcta_national.txt") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr(filename, text)
    return buf.getvalue()


@pytest.mark.asyncio
@respx.mock
async def test_sync_zip_centroids_parses_and_upserts_rows(session, test_settings):
    respx.get(GAZETTEER_URL).mock(
        return_value=httpx.Response(200, content=_zip_bytes(SAMPLE_GAZETTEER_TEXT))
    )

    synced = await sync_zip_centroids(session, test_settings)

    assert synced == 2
    rows = session.exec(select(ZipCentroid)).all()
    by_zip = {r.zip_code: r for r in rows}
    assert by_zip["94105"].latitude == pytest.approx(37.7892)
    assert by_zip["94105"].longitude == pytest.approx(-122.3945)
    assert by_zip["10001"].latitude == pytest.approx(40.750742)


@pytest.mark.asyncio
@respx.mock
async def test_sync_zip_centroids_is_idempotent(session, test_settings):
    respx.get(GAZETTEER_URL).mock(
        return_value=httpx.Response(200, content=_zip_bytes(SAMPLE_GAZETTEER_TEXT))
    )

    await sync_zip_centroids(session, test_settings)
    synced_again = await sync_zip_centroids(session, test_settings)

    assert synced_again == 2
    rows = session.exec(select(ZipCentroid)).all()
    assert len(rows) == 2  # merged, not duplicated


@pytest.mark.asyncio
@respx.mock
async def test_sync_zip_centroids_raises_on_bad_zip(session, test_settings):
    respx.get(GAZETTEER_URL).mock(return_value=httpx.Response(200, content=b"not a zip file"))

    with pytest.raises(ZipCentroidSyncError, match="not a valid zip"):
        await sync_zip_centroids(session, test_settings)


@pytest.mark.asyncio
@respx.mock
async def test_sync_zip_centroids_raises_on_unexpected_columns(session, test_settings):
    bad_text = "FOO\tBAR\n1\t2\n"
    respx.get(GAZETTEER_URL).mock(return_value=httpx.Response(200, content=_zip_bytes(bad_text)))

    with pytest.raises(ZipCentroidSyncError, match="unexpected Gazetteer file columns"):
        await sync_zip_centroids(session, test_settings)
