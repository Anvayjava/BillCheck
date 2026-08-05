import hashlib

import httpx
from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session

from app.core.config import Settings
from app.schemas.bill import Bill
from app.services.bill_text import (
    BillSection,
    fetch_bill_text_html,
    find_formatted_text_url,
    parse_bill_sections,
)
from app.services.congress_client import CongressGovClient


class BillNotFoundError(RuntimeError):
    def __init__(self, bill_id: str) -> None:
        super().__init__(f"Bill {bill_id!r} not found")


def text_hash(sections: list[BillSection]) -> str:
    combined = "\n".join(f"{s.number}:{s.text}" for s in sections)
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()[:16]


async def get_bill_or_raise(bill_id: str, session: Session) -> Bill:
    bill = await run_in_threadpool(session.get, Bill, bill_id)
    if bill is None:
        raise BillNotFoundError(bill_id)
    return bill


async def fetch_sections_for_bill(
    bill: Bill,
    settings: Settings,
    *,
    congress_client: CongressGovClient | None = None,
    text_client: httpx.AsyncClient | None = None,
) -> list[BillSection]:
    """Fetch and section a bill's real text from congress.gov."""
    owns_congress_client = congress_client is None
    congress_client = congress_client or CongressGovClient(settings)
    try:
        text_versions = await congress_client.get_bill_text_versions(
            bill.congress, bill.bill_type, bill.number
        )
    finally:
        if owns_congress_client:
            await congress_client.aclose()

    url = find_formatted_text_url(text_versions)

    owns_text_client = text_client is None
    text_client = text_client or httpx.AsyncClient(timeout=30.0)
    try:
        html = await fetch_bill_text_html(text_client, url)
    finally:
        if owns_text_client:
            await text_client.aclose()

    return parse_bill_sections(html)


async def fetch_bill_and_sections(
    bill_id: str,
    session: Session,
    settings: Settings,
    *,
    congress_client: CongressGovClient | None = None,
    text_client: httpx.AsyncClient | None = None,
) -> tuple[Bill, list[BillSection]]:
    """Look up a bill in the local cache, then fetch and section its real
    text from congress.gov. Shared by the summary and impact-estimate
    services, which both need this exact bill + real-section-text pair."""
    bill = await get_bill_or_raise(bill_id, session)
    sections = await fetch_sections_for_bill(
        bill, settings, congress_client=congress_client, text_client=text_client
    )
    return bill, sections
