"""Generates the final plain-English explanation for a ballot measure,
grounded in retrieved+reranked legislation chunks. Prompt and JSON-fence
stripping logic ported verbatim from Candid's rag/generate.py."""

import json

from openai import AsyncOpenAI

from app.core.config import Settings
from app.schemas.ballot_explain import BudgetShift, VoterContext

SYSTEM_PROMPT = """You are Candid — a nonpartisan civic guide helping everyday voters understand ballot measures.

Given legislation excerpts and a voter's personal profile, generate a structured explanation.

STRICT RULES:
1. Plain English only — no legalese, no jargon
2. Every factual claim must be traceable to a provided chunk (cite chunk_id)
3. Personal impact statement must include a dollar estimate when budget data supports it
4. Never recommend how to vote
5. Never editorialize or express political opinions
6. Max 3 sentences for plain_english_summary
7. Output ONLY valid JSON — no markdown fences, no preamble

Output schema:
{
  "plain_english_summary": "string (max 3 sentences)",
  "personal_impact_statement": "string (1 sentence with dollar estimate if possible)",
  "citations": [
    {"chunk_id": "string", "plain_translation": "string (1 sentence)"}
  ]
}"""


async def generate_explanation(
    measure_title: str,
    chunks: list[dict],
    voter_context: VoterContext,
    budget_shifts: list[BudgetShift],
    settings: Settings,
    client: AsyncOpenAI | None = None,
) -> dict:
    client = client or AsyncOpenAI(api_key=settings.groq_api_key, base_url=settings.groq_api_base_url)

    user_context = (
        f"Voter profile:\n- Housing: {voter_context.housing_status}\n"
        f"- Has children: {voter_context.has_children}\n\n"
        f"Predicted budget impact: {json.dumps([s.model_dump() for s in budget_shifts])}"
    )
    chunks_context = "\n\n".join(f"[CHUNK {c['chunk_id']}]\n{c['chunk_text']}" for c in chunks)

    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            max_tokens=1024,
            temperature=0.3,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Measure: {measure_title}\n\n{user_context}\n\nLegislation excerpts:\n{chunks_context}"},
            ],
        )
    except Exception:
        return {
            "plain_english_summary": "AI explanation temporarily unavailable. Please try again shortly.",
            "personal_impact_statement": "Impact estimate unavailable.",
            "citations": [],
        }

    raw = (response.choices[0].message.content or "").strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(raw[start:end])
            except json.JSONDecodeError:
                pass
        return {
            "plain_english_summary": "Unable to generate explanation. Please try again.",
            "personal_impact_statement": "Impact data unavailable.",
            "citations": [],
        }
