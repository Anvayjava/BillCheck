import json

import httpx
from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session

from app.core.config import Settings
from app.schemas.impact_estimate import BillImpactEstimate, BillImpactEstimateRead, ImpactPointRead
from app.schemas.user_profile import UserProfile, to_read
from app.services.bill_fetch import (
    BillNotFoundError,
    fetch_sections_for_bill,
    get_bill_or_raise,
    text_hash,
)
from app.services.bill_summarizer import GroqAPIKeyMissingError
from app.services.congress_client import CongressGovClient
from app.services.impact_estimator import DISCLAIMER, ImpactEstimator

__all__ = [
    "BillNotFoundError",
    "ProfileNotFoundError",
    "get_or_create_impact_estimate",
]


class ProfileNotFoundError(RuntimeError):
    def __init__(self, profile_id: str) -> None:
        super().__init__(f"Profile {profile_id!r} not found")


def _to_read(record: BillImpactEstimate) -> BillImpactEstimateRead | None:
    """Returns None for a row in an incompatible JSON shape — callers
    should treat that the same as a cache miss and regenerate."""
    try:
        data = json.loads(record.result_json)
        return BillImpactEstimateRead(
            bill_id=record.bill_id,
            profile_id=record.profile_id,
            applies=data["applies"],
            points=[ImpactPointRead(**p) for p in data["points"]],
            disclaimer=record.disclaimer,
            generated_at=record.generated_at,
        )
    except (json.JSONDecodeError, KeyError, TypeError):
        return None


async def get_or_create_impact_estimate(
    bill_id: str,
    profile_id: str,
    session: Session,
    settings: Settings,
    *,
    congress_client: CongressGovClient | None = None,
    text_client: httpx.AsyncClient | None = None,
    estimator: ImpactEstimator | None = None,
) -> BillImpactEstimateRead:
    """Which provisions of a bill plausibly apply to a saved profile,
    grounded strictly in the bill's real text — never a fabricated dollar
    figure or section citation (see app.services.impact_estimator)."""
    bill = await get_bill_or_raise(bill_id, session)

    profile_row = await run_in_threadpool(session.get, UserProfile, profile_id)
    if profile_row is None:
        raise ProfileNotFoundError(profile_id)
    profile = to_read(profile_row)

    # Fail fast on a missing Groq key before spending a congress.gov call.
    if estimator is None and not settings.groq_api_key:
        raise GroqAPIKeyMissingError()

    sections = await fetch_sections_for_bill(
        bill, settings, congress_client=congress_client, text_client=text_client
    )
    cache_id = f"{bill_id}:{profile_id}:{text_hash(sections)}"

    cached = await run_in_threadpool(session.get, BillImpactEstimate, cache_id)
    if cached is not None:
        cached_read = _to_read(cached)
        if cached_read is not None:
            return cached_read

    estimator = estimator or ImpactEstimator(settings)
    result = await estimator.estimate(sections, profile)

    record = BillImpactEstimate(
        id=cache_id,
        bill_id=bill_id,
        profile_id=profile_id,
        text_hash=cache_id.rsplit(":", 1)[1],
        result_json=result.model_dump_json(),
        disclaimer=DISCLAIMER,
    )

    def _save() -> None:
        session.merge(record)
        session.commit()

    await run_in_threadpool(_save)

    return BillImpactEstimateRead(
        bill_id=bill_id,
        profile_id=profile_id,
        applies=result.applies,
        points=[
            ImpactPointRead(reasoning=p.reasoning, section_number=p.section_number)
            for p in result.points
        ],
        disclaimer=DISCLAIMER,
        generated_at=record.generated_at,
    )
