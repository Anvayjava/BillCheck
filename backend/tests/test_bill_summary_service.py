import json

import httpx
import pytest
import respx

from app.schemas.bill import Bill
from app.schemas.bill_summary import BillSummary
from app.services.bill_summarizer import BillSummaryResult
from app.services.bill_summary_service import (
    BillNotFoundError,
    _text_hash,
    get_or_create_bill_summary,
)
from app.services.bill_text import parse_bill_sections

TEXT_VERSIONS = [
    {
        "type": "Introduced in House",
        "formats": [
            {"type": "Formatted Text", "url": "https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm"},
        ],
    }
]

SAMPLE_HTML = """
<html><body><pre>
SEC. 1. SHORT TITLE.

This Act may be cited as the "Example Act".

SEC. 2. INCOME THRESHOLD ADJUSTMENT.

the income threshold shall be increased by $500 for each qualifying dependent.
</pre></body></html>
"""


class _FakeCongressClient:
    def __init__(self, text_versions):
        self._text_versions = text_versions
        self.call_count = 0

    async def get_bill_text_versions(self, congress, bill_type, number):
        self.call_count += 1
        return self._text_versions


class _FakeSummarizer:
    def __init__(self, result):
        self._result = result
        self.call_count = 0

    async def summarize(self, sections):
        self.call_count += 1
        return self._result


def _seed_bill(session) -> Bill:
    bill = Bill(
        id="119-hr-1",
        congress=119,
        bill_type="hr",
        number=1,
        title="Test Bill",
        congress_gov_url_cached="https://www.congress.gov/bill/119th-congress/house-bill/1",
    )
    session.add(bill)
    session.commit()
    return bill


@pytest.mark.asyncio
async def test_raises_bill_not_found_for_unknown_bill(session, test_settings):
    with pytest.raises(BillNotFoundError):
        await get_or_create_bill_summary("nope", session, test_settings)


@pytest.mark.asyncio
@respx.mock
async def test_generates_summary_and_serves_cache_on_second_call(session, test_settings):
    _seed_bill(session)
    respx.get("https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm").mock(
        return_value=httpx.Response(200, text=SAMPLE_HTML)
    )

    fake_congress = _FakeCongressClient(TEXT_VERSIONS)
    result = BillSummaryResult(
        summary="Raises the income threshold by $500 per dependent.",
        section_numbers=["2"],
    )
    fake_summarizer = _FakeSummarizer(result)

    async with httpx.AsyncClient() as text_client:
        summary = await get_or_create_bill_summary(
            "119-hr-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client,
            summarizer=fake_summarizer,
        )

    assert summary.bill_id == "119-hr-1"
    assert summary.summary == "Raises the income threshold by $500 per dependent."
    assert summary.section_numbers == ["2"]
    assert "not official CBO/JCT" in summary.disclaimer
    assert fake_summarizer.call_count == 1

    async with httpx.AsyncClient() as text_client2:
        summary2 = await get_or_create_bill_summary(
            "119-hr-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client2,
            summarizer=fake_summarizer,
        )

    assert summary2.summary == summary.summary
    assert fake_summarizer.call_count == 1  # unchanged — served from cache


@pytest.mark.asyncio
@respx.mock
async def test_stale_old_format_cache_row_is_treated_as_a_miss(session, test_settings):
    # A row saved under the previous itemized-points JSON shape should be
    # regenerated, not crash or serve stale/incompatible data.
    _seed_bill(session)
    respx.get("https://www.congress.gov/119/bills/hr1/BILLS-119hr1ih.htm").mock(
        return_value=httpx.Response(200, text=SAMPLE_HTML)
    )

    sections = parse_bill_sections(SAMPLE_HTML)
    cache_id = f"119-hr-1:{_text_hash(sections)}"
    session.add(
        BillSummary(
            id=cache_id,
            bill_id="119-hr-1",
            text_hash=cache_id.split(":", 1)[1],
            points_json=json.dumps({"points": [{"claim": "old", "section_number": "2"}]}),
            disclaimer="old disclaimer",
        )
    )
    session.commit()

    fake_congress = _FakeCongressClient(TEXT_VERSIONS)
    fake_summarizer = _FakeSummarizer(
        BillSummaryResult(summary="Fresh summary.", section_numbers=["2"])
    )

    async with httpx.AsyncClient() as text_client:
        summary = await get_or_create_bill_summary(
            "119-hr-1",
            session,
            test_settings,
            congress_client=fake_congress,
            text_client=text_client,
            summarizer=fake_summarizer,
        )

    assert summary.summary == "Fresh summary."
    assert fake_summarizer.call_count == 1
