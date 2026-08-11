import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.schemas.ballot_explain import VoterContext
from app.services.ballot_rag_rerank import rerank_chunks


def _mock_client(content: str):
    client = MagicMock()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    client.chat.completions.create = AsyncMock(return_value=response)
    return client


@pytest.mark.asyncio
async def test_reranks_and_keeps_top_four():
    chunks = [{"chunk_id": f"c{i}", "chunk_text": "text", "score": 0.5} for i in range(6)]
    scores = json.dumps([{"chunk_id": f"c{i}", "score": i / 10} for i in range(6)])
    client = _mock_client(scores)
    settings = Settings(groq_api_key="fake")

    result = await rerank_chunks(chunks, VoterContext(), "Test Measure", settings, client=client)

    assert len(result) == 4
    assert result[0]["chunk_id"] == "c5"  # highest score first


@pytest.mark.asyncio
async def test_empty_chunks_returns_empty():
    settings = Settings(groq_api_key="fake")
    result = await rerank_chunks([], VoterContext(), "Test Measure", settings, client=_mock_client("[]"))
    assert result == []


@pytest.mark.asyncio
async def test_malformed_json_falls_back_to_original_scores():
    chunks = [{"chunk_id": "c1", "chunk_text": "text", "score": 0.7}]
    client = _mock_client("not json")
    settings = Settings(groq_api_key="fake")

    result = await rerank_chunks(chunks, VoterContext(), "Test Measure", settings, client=client)

    assert result[0]["relevance_score"] == 0.7
