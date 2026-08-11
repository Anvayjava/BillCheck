from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.schemas.ballot_explain import VoterContext
from app.services.ballot_rag_generate import generate_explanation


def _mock_client(content: str):
    client = MagicMock()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    client.chat.completions.create = AsyncMock(return_value=response)
    return client


@pytest.mark.asyncio
async def test_parses_valid_json_response():
    content = (
        '{"plain_english_summary": "This bill funds housing.", '
        '"personal_impact_statement": "Could save you $200/yr.", '
        '"citations": [{"chunk_id": "c1", "plain_translation": "Simple explanation."}]}'
    )
    client = _mock_client(content)
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation(
        "Test Measure", [{"chunk_id": "c1", "chunk_text": "text"}], VoterContext(), [], settings, client=client
    )

    assert result["plain_english_summary"] == "This bill funds housing."
    assert result["citations"][0]["chunk_id"] == "c1"


@pytest.mark.asyncio
async def test_strips_markdown_fences():
    content = '```json\n{"plain_english_summary": "ok", "personal_impact_statement": "ok", "citations": []}\n```'
    client = _mock_client(content)
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation("Test", [], VoterContext(), [], settings, client=client)

    assert result["plain_english_summary"] == "ok"


@pytest.mark.asyncio
async def test_api_failure_returns_graceful_fallback():
    client = MagicMock()
    client.chat.completions.create = AsyncMock(side_effect=RuntimeError("boom"))
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation("Test", [], VoterContext(), [], settings, client=client)

    assert "unavailable" in result["personal_impact_statement"].lower()
    assert result["citations"] == []
