import httpx
import pytest
import respx

from app.services.bill_text import (
    BillNotSectionedError,
    BillTextUnavailableError,
    fetch_bill_text_html,
    find_formatted_text_url,
    parse_bill_sections,
)

# Hand-trimmed excerpt of the HTML shape congress.gov serves for a bill's
# "Formatted Text" — used only to test our parsing.
SAMPLE_BILL_HTML = """
<html><body>
<pre>
A BILL
To do a thing.

SEC. 1. SHORT TITLE.

This Act may be cited as the "Example Act".

SEC. 2. INCOME THRESHOLD ADJUSTMENT.

For taxable years beginning after December 31, 2026, the income threshold
under section 32 shall be increased by $500 for each qualifying dependent.

SEC. 3. EFFECTIVE DATE.

This Act takes effect on the date of enactment.
</pre>
</body></html>
"""

TEXT_VERSIONS = [
    {
        "type": "Introduced in House",
        "formats": [
            {"type": "PDF", "url": "https://www.congress.gov/119/bills/hr1234/BILLS-119hr1234ih.pdf"},
            {"type": "Formatted Text", "url": "https://www.congress.gov/119/bills/hr1234/BILLS-119hr1234ih.htm"},
        ],
    }
]


def test_find_formatted_text_url_picks_formatted_text_format():
    url = find_formatted_text_url(TEXT_VERSIONS)
    assert url == "https://www.congress.gov/119/bills/hr1234/BILLS-119hr1234ih.htm"


def test_find_formatted_text_url_raises_when_no_versions():
    with pytest.raises(BillTextUnavailableError, match="no text versions"):
        find_formatted_text_url([])


def test_find_formatted_text_url_raises_when_format_missing():
    with pytest.raises(BillTextUnavailableError, match="Formatted Text"):
        find_formatted_text_url([{"type": "Introduced in House", "formats": [{"type": "PDF", "url": "x"}]}])


@pytest.mark.asyncio
@respx.mock
async def test_fetch_bill_text_html_downloads_document():
    url = "https://www.congress.gov/119/bills/hr1234/BILLS-119hr1234ih.htm"
    respx.get(url).mock(return_value=httpx.Response(200, text=SAMPLE_BILL_HTML))

    async with httpx.AsyncClient() as client:
        html = await fetch_bill_text_html(client, url)

    assert "Example Act" in html


def test_parse_bill_sections_splits_by_section_heading():
    sections = parse_bill_sections(SAMPLE_BILL_HTML)

    assert [s.number for s in sections] == ["1", "2", "3"]
    assert sections[0].heading == "SHORT TITLE"
    assert "Example Act" in sections[0].text

    assert sections[1].heading == "INCOME THRESHOLD ADJUSTMENT"
    assert "$500" in sections[1].text
    assert "section 32" in sections[1].text

    assert sections[2].heading == "EFFECTIVE DATE"


def test_parse_bill_sections_raises_when_no_sections_found():
    with pytest.raises(BillNotSectionedError, match="no numbered sections"):
        parse_bill_sections("<html><body><p>No sections here.</p></body></html>")
