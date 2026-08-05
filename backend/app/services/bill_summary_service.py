import json

import httpx
from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session

from app.core.config import Settings
from app.schemas.bill_summary import BillSummary, BillSummaryRead
from app.services.bill_fetch import BillNotFoundError, fetch_sections_for_bill, get_bill_or_raise
from app.services.bill_fetch import text_hash as _text_hash
from app.services.bill_summarizer import DISCLAIMER, BillSummarizer, GroqAPIKeyMissingError
from app.services.congress_client import CongressGovClient

__all__ = ["BillNotFoundError", "get_or_create_bill_summary"]


def _to_read(record: BillSummary) -> BillSummaryRead | None:
    """Returns None for a row stored under an older, incompatible JSON
    shape (e.g. the previous itemized-points format) — callers should
    treat that the same as a cache miss and regenerate."""
    try:
        data = json.loads(record.points_json)
        return BillSummaryRead(
            bill_id=record.bill_id,
            summary=data["summary"],
            section_numbers=data["section_numbers"],
            disclaimer=record.disclaimer,
            generated_at=record.generated_at,
        )
    except (json.JSONDecodeError, KeyError, TypeError):
        return None


async def get_or_create_bill_summary(
    bill_id: str,
    session: Session,
    settings: Settings,
    *,
    congress_client: CongressGovClient | None = None,
    text_client: httpx.AsyncClient | None = None,
    summarizer: BillSummarizer | None = None,
) -> BillSummaryRead:
    """Fetch a bill's real text from congress.gov, split it into sections,
    and return a cached (or freshly generated) 1-2 sentence plain-language
    summary, with every cited section number verified against the bill's
    actual sections."""
    bill = await get_bill_or_raise(bill_id, session)

    # Fail fast on a missing Groq key before spending a congress.gov call.
    # A cached summary could in principle still be served without a key,
    # but that requires fetching text first to compute the cache key, so
    # we'd pay the network cost either way — fail here instead.
    if summarizer is None and not settings.groq_api_key:
        raise GroqAPIKeyMissingError()

    sections = await fetch_sections_for_bill(
        bill, settings, congress_client=congress_client, text_client=text_client
    )
    cache_id = f"{bill_id}:{_text_hash(sections)}"

    cached = await run_in_threadpool(session.get, BillSummary, cache_id)
    if cached is not None:
        cached_read = _to_read(cached)
        if cached_read is not None:
            return cached_read

    summarizer = summarizer or BillSummarizer(settings)
    result = await summarizer.summarize(sections)

    record = BillSummary(
        id=cache_id,
        bill_id=bill_id,
        text_hash=cache_id.split(":", 1)[1],
        points_json=result.model_dump_json(),
        disclaimer=DISCLAIMER,
    )

    def _save() -> None:
        session.merge(record)
        session.commit()

    await run_in_threadpool(_save)

    return BillSummaryRead(
        bill_id=bill_id,
        summary=result.summary,
        section_numbers=result.section_numbers,
        disclaimer=DISCLAIMER,
        generated_at=record.generated_at,
    )
