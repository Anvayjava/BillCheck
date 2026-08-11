"""Reranks retrieved legislation chunks by relevance to a specific voter's
profile, using the same Groq-via-OpenAI-SDK pattern as
app/services/impact_estimator.py. Prompt ported verbatim from Candid's
rag/rerank.py."""

import json

from openai import AsyncOpenAI

from app.core.config import Settings
from app.schemas.ballot_explain import VoterContext

RERANK_PROMPT = """You are evaluating how relevant a legislative text chunk is to a specific voter's profile.

Voter profile:
- Housing status: {housing_status}
- Has children: {has_children}

Ballot measure context: {measure_title}

Score each chunk 0.0-1.0:
- 1.0 = directly describes financial or lifestyle impact for this exact voter profile
- 0.5 = relevant to the measure but not specific to this voter type
- 0.0 = procedural/legal boilerplate with no voter-facing impact

Output ONLY a JSON array: [{{"chunk_id": "...", "score": 0.0}}]
No preamble, no markdown fences.

Chunks:
{chunks_json}"""


async def rerank_chunks(
    chunks: list[dict],
    voter_context: VoterContext,
    measure_title: str,
    settings: Settings,
    client: AsyncOpenAI | None = None,
) -> list[dict]:
    if not chunks:
        return []

    client = client or AsyncOpenAI(api_key=settings.groq_api_key, base_url=settings.groq_api_base_url)

    prompt = RERANK_PROMPT.format(
        housing_status=voter_context.housing_status,
        has_children=voter_context.has_children,
        measure_title=measure_title,
        chunks_json=json.dumps([{"chunk_id": c["chunk_id"], "chunk_text": c["chunk_text"][:300]} for c in chunks]),
    )

    score_map: dict[str, float] = {}
    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            max_tokens=512,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = (response.choices[0].message.content or "").strip()
        raw = raw.removeprefix("```json").removesuffix("```").strip()
        scores = json.loads(raw)
        score_map = {s["chunk_id"]: s["score"] for s in scores}
    except Exception:
        pass  # fall back to each chunk's own retrieval score below

    for chunk in chunks:
        fallback = chunk.get("relevance_score") or chunk.get("score", 0.5)
        chunk["relevance_score"] = score_map.get(chunk["chunk_id"], fallback)

    return sorted(chunks, key=lambda x: x["relevance_score"], reverse=True)[:4]
