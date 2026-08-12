import asyncio
import json
import math
import re

import httpx
from sqlmodel import Session, select

from app.core.config import Settings
from app.schemas.facility import FacilityCache, FacilityRead, NearbyFacilitiesRead
from app.schemas.zip_centroid import ZipCentroid
from app.services.zip_centroid_sync import sync_zip_centroids

# Meters. Wide enough to catch a ZIP's nearest hospital/park/bank even in
# lower-density areas, without pulling in an entire metro area. Kept
# smaller than an initial 8km attempt — Overpass's shared public instance
# rate-limits/times out on wide, multi-tag queries, and every (zip, topic)
# combination is only ever queried once thanks to FacilityCache below, so
# there's no need to over-fetch on the first request.
RADIUS_METERS = 5000
MAX_RESULTS_PER_TOPIC = 15

# Each (zip, topic) pair is only ever fetched from Overpass once — cached
# forever after — so it's worth retrying patiently through the shared
# public instance's rate limiting (429) and occasional timeouts (504)
# rather than surfacing a failure a later cache-hit would never see again.
_MAX_RETRIES = 4
_RETRY_BACKOFF_SECONDS = 8.0

# Real OpenStreetMap tags mapped to the topics a saved profile can pick as
# "things I care about." Deliberately only tags that correspond to a named,
# recognizable real-world place — never an invented category. "Economy" and
# "Other" are inherently fuzzier than "Healthcare"/"Environment" since no
# single OSM tag means "the economy," so these lean on the closest genuine
# real-world analogues (banks/commercial centers; civic/government
# buildings) rather than anything fabricated.
TOPIC_TAGS: dict[str, list[tuple[str, str]]] = {
    "healthcare": [
        ("amenity", "^(hospital|clinic|doctors|pharmacy)$"),
        ("healthcare", "^(hospital|clinic|centre)$"),
    ],
    "environment": [
        ("leisure", "^(park|nature_reserve|garden)$"),
        ("landuse", "^(forest|recreation_ground)$"),
        ("amenity", "^(recycling)$"),
    ],
    "economy": [
        ("amenity", "^(bank|marketplace)$"),
        ("office", "^(company|coworking|financial)$"),
        ("shop", "^(mall|department_store)$"),
    ],
    "other": [
        ("amenity", "^(townhall|courthouse|post_office|police|library)$"),
        ("office", "^government$"),
    ],
}


class FacilityLookupError(RuntimeError):
    pass


class ZipCentroidMissingError(FacilityLookupError):
    def __init__(self, zip_code: str) -> None:
        super().__init__(f"No coordinates on file for ZIP {zip_code!r}.")


class UnknownTopicError(FacilityLookupError):
    def __init__(self, topic: str) -> None:
        super().__init__(f"Unknown map topic {topic!r} — expected one of {sorted(TOPIC_TAGS)}.")


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * earth_radius_km * math.asin(math.sqrt(a))


def _build_query(topic: str, *, radius: int, lat: float, lon: float) -> str:
    clauses = []
    for key, pattern in TOPIC_TAGS[topic]:
        clauses.append(f'  node["{key}"~"{pattern}"](around:{radius},{lat},{lon});')
        clauses.append(f'  way["{key}"~"{pattern}"](around:{radius},{lat},{lon});')
    body = "\n".join(clauses)
    limit = MAX_RESULTS_PER_TOPIC * 4
    return f"[out:json][timeout:25];\n(\n{body}\n);\nout center {limit};\n"


def _matches_topic(tags: dict[str, str], topic: str) -> bool:
    for key, pattern in TOPIC_TAGS[topic]:
        value = tags.get(key)
        if value and re.match(pattern, value):
            return True
    return False


async def _fetch_topic_from_overpass(
    topic: str, lat: float, lon: float, settings: Settings, client: httpx.AsyncClient
) -> list[dict[str, object]]:
    query = _build_query(topic, radius=RADIUS_METERS, lat=lat, lon=lon)

    last_error: Exception | None = None
    payload: dict[str, object] | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = await client.post(
                settings.overpass_api_base_url,
                data={"data": query},
                # Overpass's server 406s httpx's default Accept header —
                # send what a normal browser/curl request would.
                headers={
                    "Accept": "*/*",
                    "User-Agent": "BillCheck/1.0 (+congress.gov bill tracker)",
                },
            )
            if response.status_code == 429 or response.status_code >= 500:
                last_error = httpx.HTTPStatusError(
                    f"Overpass returned {response.status_code}", request=response.request, response=response
                )
            else:
                response.raise_for_status()
                payload = response.json()
                break
        except httpx.HTTPError as exc:
            last_error = exc

        if attempt < _MAX_RETRIES:
            await asyncio.sleep(_RETRY_BACKOFF_SECONDS * (attempt + 1))

    if payload is None:
        raise httpx.HTTPError(  # noqa: TRY004 — deliberately generic, caller wraps it
            f"Overpass request for topic {topic!r} failed after {_MAX_RETRIES + 1} attempts: {last_error}"
        )

    seen: set[tuple[str, float, float]] = set()
    results: list[dict[str, object]] = []
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        name = tags.get("name")
        if not name or not _matches_topic(tags, topic):
            continue

        el_lat = element.get("lat")
        el_lon = element.get("lon")
        if el_lat is None or el_lon is None:
            center = element.get("center") or {}
            el_lat, el_lon = center.get("lat"), center.get("lon")
        if el_lat is None or el_lon is None:
            continue

        dedupe_key = (name, round(el_lat, 4), round(el_lon, 4))
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        category = (
            tags.get("healthcare")
            or tags.get("amenity")
            or tags.get("leisure")
            or tags.get("office")
            or tags.get("shop")
            or tags.get("landuse")
            or topic
        )
        results.append(
            {"name": name, "category": category, "latitude": el_lat, "longitude": el_lon}
        )

    results = results[: MAX_RESULTS_PER_TOPIC * 2]
    return results


async def find_nearby_facilities(
    zip_code: str,
    topics: list[str],
    session: Session,
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> NearbyFacilitiesRead:
    """Real, named places near a ZIP's centroid for the given topics,
    sourced from OpenStreetMap's Overpass API and cached per (zip, topic)
    in FacilityCache — Overpass's shared public instance can't handle a
    live query on every request, so each combination is only ever fetched
    once. Distance is computed fresh against the ZIP's real Census/GeoNames
    centroid, same coordinate the district lookup uses."""
    for topic in topics:
        if topic not in TOPIC_TAGS:
            raise UnknownTopicError(topic)

    centroid = session.get(ZipCentroid, zip_code)
    if centroid is None:
        any_row = session.exec(select(ZipCentroid).limit(1)).first()
        if any_row is None:
            await sync_zip_centroids(session, settings)
            centroid = session.get(ZipCentroid, zip_code)

    if centroid is None:
        raise ZipCentroidMissingError(zip_code)

    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=30.0)

    facilities: list[FacilityRead] = []
    try:
        for topic in topics:
            cache_id = f"{zip_code}:{topic}"
            cached = session.get(FacilityCache, cache_id)

            if cached is None:
                try:
                    raw_results = await _fetch_topic_from_overpass(
                        topic, centroid.latitude, centroid.longitude, settings, client
                    )
                except (httpx.HTTPError, ValueError) as exc:
                    raise FacilityLookupError(
                        f"Overpass request failed for topic {topic!r}: {exc}"
                    ) from exc

                cached = FacilityCache(
                    id=cache_id,
                    zip_code=zip_code,
                    topic=topic,
                    facilities_json=json.dumps(raw_results),
                )
                session.merge(cached)
                session.commit()
                raw_list = raw_results
            else:
                raw_list = json.loads(cached.facilities_json)

            for item in raw_list:
                facilities.append(
                    FacilityRead(
                        name=item["name"],
                        category=item["category"],
                        topic=topic,
                        latitude=item["latitude"],
                        longitude=item["longitude"],
                        distance_km=round(
                            _haversine_km(
                                centroid.latitude, centroid.longitude, item["latitude"], item["longitude"]
                            ),
                            2,
                        ),
                    )
                )
    finally:
        if owns_client:
            await client.aclose()

    facilities.sort(key=lambda f: f.distance_km)

    # Cap per-topic, not just overall, so one dense category (e.g. banks)
    # can't crowd out a sparser one (e.g. parks) in the final list.
    per_topic_counts: dict[str, int] = {}
    capped: list[FacilityRead] = []
    for facility in facilities:
        count = per_topic_counts.get(facility.topic, 0)
        if count >= MAX_RESULTS_PER_TOPIC:
            continue
        per_topic_counts[facility.topic] = count + 1
        capped.append(facility)

    return NearbyFacilitiesRead(
        zip_code=zip_code,
        center_latitude=centroid.latitude,
        center_longitude=centroid.longitude,
        facilities=capped,
    )
