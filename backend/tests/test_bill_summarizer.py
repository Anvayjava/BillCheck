import json
from typing import Any

import httpx
import pytest
from openai import APIStatusError

from app.core.config import Settings
from app.services.bill_summarizer import (
    BillSummarizer,
    BillSummarizerError,
    GroqAPIKeyMissingError,
)
from app.services.bill_text import BillSection

SECTIONS = [
    BillSection(number="1", heading="SHORT TITLE", text='This Act may be cited as the "Example Act".'),
    BillSection(
        number="2",
        heading="INCOME THRESHOLD ADJUSTMENT",
        text="the income threshold under section 32 shall be increased by $500 for each qualifying dependent.",
    ),
]


class _FakeMessage:
    def __init__(self, content: str | None) -> None:
        self.content = content


class _FakeChoice:
    def __init__(self, content: str | None) -> None:
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content: str | None) -> None:
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    def __init__(self, content: str | None) -> None:
        self._content = content
        self.last_call: dict[str, Any] | None = None

    async def create(self, **kwargs: Any) -> _FakeResponse:
        self.last_call = kwargs
        return _FakeResponse(self._content)


class _FakeChat:
    def __init__(self, content: str | None) -> None:
        self.completions = _FakeCompletions(content)


class _FakeAsyncOpenAI:
    def __init__(self, content: str | None) -> None:
        self.chat = _FakeChat(content)


class _FailingCompletions:
    """Simulates the SDK's error-body shapes across providers: a bare
    string, a {"error": "..."} dict, or a list containing
    {"error": {"message": "..."}}."""

    def __init__(self, body: object) -> None:
        self._body = body

    async def create(self, **kwargs: Any) -> None:
        request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        response = httpx.Response(403, request=request, text="ignored")
        raise APIStatusError("permission denied", response=response, body=self._body)


class _FailingAsyncOpenAI:
    def __init__(self, body: object) -> None:
        self.chat = type("Chat", (), {"completions": _FailingCompletions(body)})()


def test_raises_when_groq_key_missing():
    settings = Settings(congress_api_key="fake", groq_api_key=None)
    with pytest.raises(GroqAPIKeyMissingError):
        BillSummarizer(settings)


@pytest.mark.asyncio
async def test_summarize_parses_valid_json_response():
    payload = {
        "summary": "Increases the income threshold by $500 for each qualifying dependent.",
        "section_numbers": ["2"],
    }
    fake_client = _FakeAsyncOpenAI(json.dumps(payload))
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    result = await summarizer.summarize(SECTIONS)

    assert "$500" in result.summary
    assert result.section_numbers == ["2"]
    assert fake_client.chat.completions.last_call["model"] == settings.groq_model


@pytest.mark.asyncio
async def test_summarize_raises_on_malformed_json():
    fake_client = _FakeAsyncOpenAI("not json at all")
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(BillSummarizerError, match="malformed"):
        await summarizer.summarize(SECTIONS)


@pytest.mark.asyncio
async def test_summarize_raises_on_empty_response():
    fake_client = _FakeAsyncOpenAI(None)
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(BillSummarizerError, match="empty"):
        await summarizer.summarize(SECTIONS)


@pytest.mark.asyncio
async def test_summarize_normalizes_section_prefix_in_citation():
    # Models sometimes echo "SEC. 2" instead of the bare "2" the prompt
    # asks for — this should be normalized, not rejected as fabricated.
    payload = {
        "summary": "Increases the income threshold by $500 per dependent.",
        "section_numbers": ["SEC. 2"],
    }
    fake_client = _FakeAsyncOpenAI(json.dumps(payload))
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    result = await summarizer.summarize(SECTIONS)

    assert result.section_numbers == ["2"]


@pytest.mark.asyncio
async def test_summarize_rejects_fabricated_section_citation():
    payload = {
        "summary": "Does something in a section that doesn't exist.",
        "section_numbers": ["99"],
    }
    fake_client = _FakeAsyncOpenAI(json.dumps(payload))
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(BillSummarizerError, match="not in the bill text"):
        await summarizer.summarize(SECTIONS)


@pytest.mark.asyncio
async def test_summarize_wraps_api_errors_with_dict_body():
    fake_client = _FailingAsyncOpenAI({"code": "permission-denied", "error": "no credits or licenses"})
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(BillSummarizerError, match="Groq request failed \\(403\\): no credits or licenses"):
        await summarizer.summarize(SECTIONS)


@pytest.mark.asyncio
async def test_summarize_wraps_api_errors_with_bare_string_body():
    fake_client = _FailingAsyncOpenAI("no credits or licenses yet")
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(
        BillSummarizerError, match="Groq request failed \\(403\\): no credits or licenses yet"
    ):
        await summarizer.summarize(SECTIONS)


@pytest.mark.asyncio
async def test_summarize_wraps_api_errors_with_list_body():
    # Some OpenAI-compatible providers (e.g. Gemini's compat layer) return
    # a list containing {"error": {"message": "..."}} — kept as a shape our
    # shared error-extraction helper still needs to handle correctly.
    body = [{"error": {"code": 429, "message": "quota exceeded", "status": "RESOURCE_EXHAUSTED"}}]
    fake_client = _FailingAsyncOpenAI(body)
    settings = Settings(congress_api_key="fake", groq_api_key="fake-groq-key")
    summarizer = BillSummarizer(settings, client=fake_client)

    with pytest.raises(BillSummarizerError, match="Groq request failed \\(403\\): quota exceeded"):
        await summarizer.summarize(SECTIONS)
