import json
from typing import Any

from openai import APIConnectionError, APIStatusError, AsyncOpenAI
from pydantic import BaseModel, ValidationError, field_validator

from app.core.config import Settings
from app.services.bill_text import BillSection
from app.services.llm_provider_utils import extract_error_detail, strip_section_prefix

DISCLAIMER = (
    "This is an automated, plain-language estimate generated from the bill's "
    "actual text. It is not official CBO/JCT analysis, legal advice, or "
    "financial advice."
)

SYSTEM_PROMPT = (
    "You are a legislative analyst producing an extremely short plain-language "
    "summary of a bill for a general audience. You are given the bill's "
    "section numbers, headings, and full text. Write ONE to TWO sentences, "
    "maximum, capturing the bill's single most important effect in plain "
    "English — not a list, not a paragraph, just 1-2 sentences. Every claim "
    "in the summary must be directly supported by the provided text. Never "
    "invent a section number, a dollar figure, or any fact not present in "
    "the provided text. List every section number your summary draws from "
    'in section_numbers, as bare identifiers (e.g. "2" or "2A", not "SEC. 2" '
    "or \"Section 2\"). Respond with JSON only, matching exactly this shape: "
    '{"summary": string, "section_numbers": [string, ...]}'
)


class BillSummaryResult(BaseModel):
    summary: str
    section_numbers: list[str]

    @field_validator("section_numbers")
    @classmethod
    def strip_section_prefixes(cls, values: list[str]) -> list[str]:
        return [strip_section_prefix(v) for v in values]


class BillSummarizerError(RuntimeError):
    pass


class GroqAPIKeyMissingError(BillSummarizerError):
    def __init__(self) -> None:
        super().__init__(
            "GROQ_API_KEY is not set. Get a key at https://console.groq.com/keys "
            "and add it to backend/.env before generating summaries."
        )


def _sections_to_prompt(sections: list[BillSection], max_chars_per_section: int = 4000) -> str:
    parts = [
        f"SEC. {section.number}. {section.heading}\n{section.text[:max_chars_per_section]}"
        for section in sections
    ]
    return "\n\n".join(parts)


class BillSummarizer:
    """Thin wrapper around Groq's OpenAI-compatible API that turns real
    bill section text into a 1-2 sentence plain-language summary, with
    every cited section number checked against the bill's actual
    sections."""

    def __init__(self, settings: Settings, client: AsyncOpenAI | None = None) -> None:
        if not settings.groq_api_key:
            raise GroqAPIKeyMissingError()
        self._model = settings.groq_model
        self._client = client or AsyncOpenAI(
            api_key=settings.groq_api_key, base_url=settings.groq_api_base_url
        )

    async def summarize(self, sections: list[BillSection]) -> BillSummaryResult:
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _sections_to_prompt(sections)},
                ],
                response_format={"type": "json_object"},
            )
        except APIStatusError as exc:
            detail = extract_error_detail(exc.body, exc.message)
            raise BillSummarizerError(f"Groq request failed ({exc.status_code}): {detail}") from exc
        except APIConnectionError as exc:
            raise BillSummarizerError(f"Could not reach Groq: {exc}") from exc

        content = response.choices[0].message.content
        if not content:
            raise BillSummarizerError("Groq returned an empty response")

        try:
            data: dict[str, Any] = json.loads(content)
            result = BillSummaryResult.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise BillSummarizerError(f"Groq returned malformed summary JSON: {exc}") from exc

        real_section_numbers = {section.number for section in sections}
        for cited in result.section_numbers:
            if cited not in real_section_numbers:
                raise BillSummarizerError(
                    f"Groq cited section {cited!r}, which is not in the bill text"
                )

        return result
