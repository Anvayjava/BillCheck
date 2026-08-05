import re
from dataclasses import dataclass
from typing import Any

import httpx
from bs4 import BeautifulSoup

SECTION_HEADING_RE = re.compile(r"^SEC\.\s*(\d+[A-Za-z]?)\.\s*(.*)$")


class BillTextError(RuntimeError):
    pass


class BillTextUnavailableError(BillTextError):
    """The bill's text isn't published yet — this is transient; it may
    become available once congress.gov catches up (usually within a few
    days of introduction)."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"No bill text available: {reason}")


class BillNotSectionedError(BillTextError):
    """The bill's text has no numbered "SEC." structure to cite — this is
    permanent, not transient. Common for simple/joint/concurrent
    resolutions, which are often a single flowing "Resolved, That..."
    clause rather than a series of sections."""

    def __init__(self) -> None:
        super().__init__(
            "This bill has no numbered sections to summarize — common for resolutions, "
            "which are often a single resolving clause rather than a series of sections."
        )


@dataclass(frozen=True)
class BillSection:
    number: str
    heading: str
    text: str


def find_formatted_text_url(text_versions: list[dict[str, Any]]) -> str:
    """Pick the "Formatted Text" (HTML) URL from the most recent text version.

    congress.gov returns textVersions newest-first, each with a `formats`
    list of {type, url} pairs. We want "Formatted Text" — far simpler to
    section-split than the USLM XML variant also offered.
    """
    if not text_versions:
        raise BillTextUnavailableError("bill has no text versions yet")

    for version in text_versions:
        for fmt in version.get("formats") or []:
            if fmt.get("type") == "Formatted Text":
                return fmt["url"]

    raise BillTextUnavailableError("no 'Formatted Text' format on any text version")


async def fetch_bill_text_html(client: httpx.AsyncClient, url: str) -> str:
    """Download the bill text document. This is hosted directly on
    congress.gov (not api.congress.gov) and needs no API key."""
    response = await client.get(url)
    response.raise_for_status()
    return response.text


def parse_bill_sections(html: str) -> list[BillSection]:
    """Split formatted bill-text HTML into numbered sections.

    congress.gov's "Formatted Text" HTML renders each section starting with
    a `SEC. N. HEADING.` line. Splitting on that pattern is stable across
    bill types and far simpler than parsing the underlying USLM XML schema.
    """
    soup = BeautifulSoup(html, "html.parser")
    lines = [line.strip() for line in soup.get_text("\n").split("\n") if line.strip()]

    sections: list[BillSection] = []
    current_number: str | None = None
    current_heading = ""
    current_lines: list[str] = []

    def flush() -> None:
        if current_number is not None:
            sections.append(
                BillSection(
                    number=current_number,
                    heading=current_heading,
                    text=" ".join(current_lines).strip(),
                )
            )

    for line in lines:
        match = SECTION_HEADING_RE.match(line)
        if match:
            flush()
            current_number = match.group(1)
            current_heading = match.group(2).rstrip(".")
            current_lines = []
        elif current_number is not None:
            current_lines.append(line)

    flush()

    if not sections:
        raise BillNotSectionedError()

    return sections
