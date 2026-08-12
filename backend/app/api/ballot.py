from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.ballot_explain import Citation, ExplainRequest, ExplainResponse
from app.schemas.ballot_measure import CATEGORY_IMPACT, TOPICS, BallotMeasure, Measure, Topic
from app.schemas.user_profile import UserProfile
from app.services.ballot_budget_predict import personalize_shift, predict_budget_shifts
from app.services.ballot_cache import get_cache, set_cache
from app.services.ballot_rag_generate import generate_explanation
from app.services.ballot_rag_rerank import rerank_chunks
from app.services.ballot_rag_retrieve import retrieve_chunks
from app.services.district_lookup import ZipCentroidNotFoundError, get_district_for_zip

router = APIRouter(prefix="/api/ballot", tags=["ballot"])

# Fallback measures — returned only when the BallotMeasure table has no
# rows ingested yet for the resolved state/topic. Once OpenStates
# ingestion has run, this branch is never reached.
SAMPLE_MEASURES = [
    Measure(
        measure_id="hr-housing-2025",
        title="Affordable Housing Expansion Act",
        summary="Requires cities to zone at least 15% of new residential developments as affordable units, with rent stabilization protections for current tenants during construction periods.",
        category="housing",
        personal_annual_usd=CATEGORY_IMPACT["housing"],
    ),
    Measure(
        measure_id="hr-edu-2025",
        title="K-12 Education Funding Reform",
        summary="Redistributes state education funding to reduce per-pupil spending disparities between wealthy and lower-income districts.",
        category="education",
        personal_annual_usd=CATEGORY_IMPACT["education"],
    ),
    Measure(
        measure_id="hr-transit-2025",
        title="Regional Transit Modernization Act",
        summary="Allocates funds for expanded bus rapid transit corridors and electrification of the public bus fleet.",
        category="transportation",
        personal_annual_usd=CATEGORY_IMPACT["transportation"],
    ),
    Measure(
        measure_id="hr-safety-2025",
        title="Community Public Safety Investment Act",
        summary="Funds additional first-responder staffing, updated equipment, and community policing programs across the state.",
        category="public_safety",
        personal_annual_usd=CATEGORY_IMPACT["public_safety"],
    ),
    Measure(
        measure_id="hr-env-2025",
        title="Green Spaces & Clean Energy Act",
        summary="Directs funding toward park restoration, urban tree canopy expansion, and renewable energy infrastructure.",
        category="environment",
        personal_annual_usd=CATEGORY_IMPACT["environment"],
    ),
    Measure(
        measure_id="hr-health-2025",
        title="Community Healthcare Access Act",
        summary="Expands funding for community clinics and hospitals to reduce wait times and increase availability of care.",
        category="healthcare",
        personal_annual_usd=CATEGORY_IMPACT["healthcare"],
    ),
    Measure(
        measure_id="hr-jobs-2025",
        title="Small Business & Jobs Growth Act",
        summary="Provides grants and tax incentives to small businesses to spur local hiring and economic growth.",
        category="economy",
        personal_annual_usd=CATEGORY_IMPACT["economy"],
    ),
]

SAMPLE_MEASURES_BY_ID: dict[str, Measure] = {m.measure_id: m for m in SAMPLE_MEASURES}


@router.get("/topics", response_model=list[Topic])
async def list_topics() -> list[Topic]:
    return TOPICS


def _measure_impact(
    category: str,
    measure_id: str,
    measure_text: str,
    state: str,
    housing_status: str | None,
    household_income_bracket: str | None,
) -> float:
    """Personal $/yr impact for a measure's category in a given state.

    Falls back to the flat CATEGORY_IMPACT lookup (state-invariant) when no
    voter demographics are supplied — otherwise reuses the same state-aware
    budget model /explain uses, so the ZIP a measure is listed under actually
    changes the number shown, not just its explanation.
    """
    if not housing_status or not household_income_bracket:
        return CATEGORY_IMPACT.get(category, 0.0)
    shifts = predict_budget_shifts(measure_id, state=state, measure_text=measure_text)
    shift = next((s for s in shifts if s.category == category), None)
    if shift is None:
        return CATEGORY_IMPACT.get(category, 0.0)
    base_usd = (shift.delta_usd / (shift.delta_pct / 100)) if shift.delta_pct else 0.0
    return personalize_shift(shift.delta_pct, base_usd, category, housing_status, household_income_bracket)


@router.get("/measures", response_model=list[Measure])
async def list_measures(
    zip: str = Query(default="94601"),
    topic: str | None = Query(default=None),
    housing_status: str | None = Query(default=None),
    household_income_bracket: str | None = Query(default=None),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[Measure]:
    try:
        district = await get_district_for_zip(zip, session, settings)
        state = district.state_abbr
    except ZipCentroidNotFoundError:
        state = "CA"

    stmt = select(BallotMeasure).where(BallotMeasure.state == state)
    if topic:
        stmt = stmt.where(BallotMeasure.category == topic)
    rows = session.exec(stmt.limit(50)).all()

    if not rows:
        base = [m for m in SAMPLE_MEASURES if m.category == topic] if topic else SAMPLE_MEASURES
        return [
            m.model_copy(
                update={
                    "personal_annual_usd": _measure_impact(
                        m.category, m.measure_id, m.summary, state, housing_status, household_income_bracket
                    )
                }
            )
            for m in base
        ]

    return [
        Measure(
            measure_id=row.id,
            title=row.title,
            summary=row.summary,
            category=row.category,
            personal_annual_usd=_measure_impact(
                row.category, row.id, row.full_text, state, housing_status, household_income_bracket
            ),
        )
        for row in rows
    ]


@router.post("/explain", response_model=ExplainResponse)
async def explain_measure(
    req: ExplainRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> ExplainResponse:
    profile = session.get(UserProfile, req.profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"No profile found with id {req.profile_id!r}")

    row = session.get(BallotMeasure, req.measure_id)
    if row is None:
        sample = SAMPLE_MEASURES_BY_ID.get(req.measure_id)
        if sample is None:
            raise HTTPException(status_code=404, detail=f"No ballot measure found with id {req.measure_id!r}")
        row = BallotMeasure(
            id=sample.measure_id,
            title=sample.title,
            summary=sample.summary,
            full_text=sample.summary,
            category=sample.category,
            state="CA",
        )

    impact_state = row.state
    if req.zip:
        try:
            impact_state = (await get_district_for_zip(req.zip, session, settings)).state_abbr
        except ZipCentroidNotFoundError:
            pass

    cache_key = f"ballot-explain:{req.measure_id}:{profile.id}:{req.voter_context.housing_status}:{impact_state}"
    cached = get_cache(cache_key)
    if cached:
        return ExplainResponse.model_validate_json(cached)

    chunks = retrieve_chunks(row.full_text, row.state, settings)
    ranked_chunks = await rerank_chunks(chunks, req.voter_context, row.title, settings)
    if not ranked_chunks:
        ranked_chunks = [
            {"chunk_id": "measure-text", "chunk_text": row.full_text[:2000], "source_url": row.source_url, "relevance_score": 1.0}
        ]

    city_shifts = predict_budget_shifts(req.measure_id, state=impact_state, measure_text=row.full_text)
    budget_shifts = [
        s.model_copy(
            update={
                "personal_annual_usd": personalize_shift(
                    s.delta_pct,
                    (s.delta_usd / (s.delta_pct / 100)) if s.delta_pct else 0.0,
                    s.category,
                    req.voter_context.housing_status,
                    profile.household_income_bracket,
                )
            }
        )
        for s in city_shifts
    ]

    try:
        generated = await generate_explanation(row.title, ranked_chunks, req.voter_context, budget_shifts, settings)
    except Exception:
        generated = {
            "plain_english_summary": "We couldn't generate an AI explanation right now. The information below is sourced directly from official documents.",
            "personal_impact_statement": "Impact estimate temporarily unavailable.",
            "citations": [],
        }

    citations = [
        Citation(
            chunk_id=c["chunk_id"],
            chunk_text=c["chunk_text"][:500],
            source_url=c.get("source_url", ""),
            plain_translation=next(
                (g["plain_translation"] for g in generated.get("citations", []) if g["chunk_id"] == c["chunk_id"]),
                "See source for details.",
            ),
            relevance_score=float(c.get("relevance_score") or c.get("score") or 0.5),
        )
        for c in ranked_chunks
    ]

    confidence = sum(c.relevance_score for c in citations) / max(len(citations), 1)

    response = ExplainResponse(
        measure_id=req.measure_id,
        measure_title=row.title,
        plain_english_summary=generated.get("plain_english_summary", ""),
        personal_impact_statement=generated.get("personal_impact_statement", ""),
        citations=citations,
        budget_shifts=budget_shifts,
        confidence_score=confidence,
    )

    set_cache(cache_key, response.model_dump_json(), ttl=3600)
    return response
