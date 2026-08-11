import json
import re
from typing import Any

from openai import APIConnectionError, APIStatusError, AsyncOpenAI
from pydantic import BaseModel, field_validator

from app.core.config import Settings
from app.schemas.user_profile import UserProfileRead
from app.services.bill_summarizer import GroqAPIKeyMissingError
from app.services.bill_text import BillSection
from app.services.llm_provider_utils import extract_error_detail, strip_section_prefix

DISCLAIMER = (
    "This is an automated estimate of provisions that may apply to you, based only "
    "on the bill's actual text and the profile details you provided. It is not "
    "official CBO/JCT analysis, legal advice, tax advice, or financial advice, and "
    "it is not a precise dollar calculation."
)

_INCOME_LABELS = {
    "under_50k": "under $50,000",
    "50_100k": "$50,000 to $100,000",
    "100_200k": "$100,000 to $200,000",
    "over_200k": "over $200,000",
}

_AGE_LABELS = {
    "under_25": "under 25",
    "25_34": "25-34",
    "35_49": "35-49",
    "50_64": "50-64",
    "65_plus": "65+",
}

_COMMUTE_LABELS = {
    "drive": "drives",
    "transit": "takes public transit",
    "bike_walk": "bikes or walks",
    "wfh": "works from home",
}

SYSTEM_PROMPT = (
    "You are a legislative analyst identifying which provisions of a bill "
    "plausibly apply to a specific person, based ONLY on the bill's actual "
    "section text and the person's profile. You are given the bill's "
    "section numbers, headings, and full text, plus the person's profile "
    "(housing status, commute method, whether they have children, age "
    "bracket, household income, topics they follow, and optionally a "
    "free-text 'in their own words' note about themselves).\n\n"
    "Rules:\n"
    "1. Identify only provisions that plausibly apply to someone with this "
    "profile — e.g. a renter/owner-specific provision, a commute or "
    "transit provision, a childcare-related provision, an age-bracket "
    "program like a senior or youth benefit, an income-threshold "
    "provision. Do not force a match if nothing applies.\n"
    "2. For each applicable provision, give a short reasoning (1-2 "
    "sentences) explaining why it may apply to this profile, and the exact "
    "section number it comes from.\n"
    "3. NEVER state a specific dollar figure unless that exact figure is "
    "written in the provided bill text. Do not calculate, estimate, or "
    "infer a dollar amount for this specific person — only describe what "
    "the bill's text itself says.\n"
    "4. Never invent a section number or any fact not present in the "
    "provided text.\n"
    "5. If nothing in the bill plausibly applies to this profile, set "
    "applies to false and leave points empty.\n"
    '6. Section numbers must be bare identifiers (e.g. "2" or "2A"), '
    'not "SEC. 2" or "Section 2".\n'
    "7. The free-text note is context for deciding relevance and framing "
    "only — e.g. if they mention renting, a landlord-tenant provision is "
    "more clearly relevant. Never treat anything written in that note as a "
    "fact you can cite, and never quote or restate it as if it were part "
    "of the bill.\n\n"
    "Respond with JSON only, matching exactly this shape: "
    '{"applies": boolean, "points": [{"reasoning": string, "section_number": string}]}'
)


class ImpactPoint(BaseModel):
    reasoning: str
    section_number: str

    @field_validator("section_number")
    @classmethod
    def normalize_section_number(cls, value: str) -> str:
        return strip_section_prefix(value)


class ImpactEstimateResult(BaseModel):
    applies: bool
    points: list[ImpactPoint]


class ImpactEstimatorError(RuntimeError):
    pass


def _profile_to_prompt(profile: UserProfileRead) -> str:
    income = _INCOME_LABELS.get(profile.household_income_bracket, profile.household_income_bracket)
    age = _AGE_LABELS.get(profile.age_bracket, profile.age_bracket)
    commute = _COMMUTE_LABELS.get(profile.commute_method, profile.commute_method)
    lines = [
        f"Housing status: {profile.housing_status}",
        f"Commute: {commute}",
        f"Has children: {'true' if profile.has_children else 'false'}",
        f"Age bracket: {age}",
        f"Household income: {income}",
    ]
    if profile.topic_interests:
        lines.append(f"Topics they follow: {', '.join(profile.topic_interests)}")
    if profile.about_me:
        lines.append(f"In their own words: {profile.about_me}")
    return "\n".join(lines)


def _sections_to_prompt(sections: list[BillSection], max_chars_per_section: int = 4000) -> str:
    parts = [
        f"SEC. {section.number}. {section.heading}\n{section.text[:max_chars_per_section]}"
        for section in sections
    ]
    return "\n\n".join(parts)


_DOLLAR_AMOUNT_RE = re.compile(r"\$\s?[\d,]+(?:\.\d+)?")


def _normalize_amount(amount: str) -> str:
    return re.sub(r"[\s,]", "", amount).rstrip(".")


def _find_fabricated_dollar_amount(text: str, source_text: str) -> str | None:
    """Returns the first dollar amount in `text` that doesn't appear
    verbatim (ignoring whitespace/commas) anywhere in `source_text`, or
    None if every amount mentioned is grounded in the real bill text."""
    source_amounts = {_normalize_amount(m) for m in _DOLLAR_AMOUNT_RE.findall(source_text)}
    for match in _DOLLAR_AMOUNT_RE.findall(text):
        if _normalize_amount(match) not in source_amounts:
            return match
    return None


class ImpactEstimator:
    """Identifies which provisions of a bill plausibly apply to a given
    user profile, grounded strictly in the bill's real section text, plus
    a guard against fabricated dollar figures the model didn't lift
    verbatim from the bill."""

    def __init__(self, settings: Settings, client: AsyncOpenAI | None = None) -> None:
        if not settings.groq_api_key:
            raise GroqAPIKeyMissingError()
        self._model = settings.groq_model
        self._client = client or AsyncOpenAI(
            api_key=settings.groq_api_key, base_url=settings.groq_api_base_url
        )

    async def estimate(
        self, sections: list[BillSection], profile: UserProfileRead
    ) -> ImpactEstimateResult:
        user_content = (
            f"BILL TEXT:\n{_sections_to_prompt(sections)}\n\n"
            f"PERSON'S PROFILE:\n{_profile_to_prompt(profile)}"
        )
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                response_format={"type": "json_object"},
            )
        except APIStatusError as exc:
            detail = extract_error_detail(exc.body, exc.message)
            raise ImpactEstimatorError(f"Groq request failed ({exc.status_code}): {detail}") from exc
        except APIConnectionError as exc:
            raise ImpactEstimatorError(f"Could not reach Groq: {exc}") from exc

        content = response.choices[0].message.content
        if not content:
            raise ImpactEstimatorError("Groq returned an empty response")

        try:
            data: dict[str, Any] = json.loads(content)
            result = ImpactEstimateResult.model_validate(data)
        except Exception as exc:
            raise ImpactEstimatorError(f"Groq returned malformed estimate JSON: {exc}") from exc

        real_section_numbers = {section.number for section in sections}
        source_text = "\n".join(section.text for section in sections)
        for point in result.points:
            if point.section_number not in real_section_numbers:
                raise ImpactEstimatorError(
                    f"Groq cited section {point.section_number!r}, which is not in the bill text"
                )
            fabricated = _find_fabricated_dollar_amount(point.reasoning, source_text)
            if fabricated is not None:
                raise ImpactEstimatorError(
                    f"Groq stated {fabricated!r}, a dollar figure not present in the bill's "
                    "actual text"
                )

        return result
