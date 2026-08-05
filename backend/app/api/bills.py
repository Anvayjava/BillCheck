from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, func, or_, select

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.bill import HOUSE_BILL_TYPES, Bill, BillRead
from app.schemas.bill_summary import BillSummaryRead
from app.schemas.impact_estimate import BillImpactEstimateRead
from app.services.bill_summarizer import BillSummarizerError, GroqAPIKeyMissingError
from app.services.bill_summary_service import BillNotFoundError, get_or_create_bill_summary
from app.services.bill_sync import sync_bills
from app.services.bill_text import BillNotSectionedError, BillTextError
from app.services.congress_client import CongressAPIError, CongressGovClient
from app.services.impact_estimate_service import (
    ProfileNotFoundError,
    get_or_create_impact_estimate,
)
from app.services.impact_estimator import ImpactEstimatorError

router = APIRouter(prefix="/api/bills", tags=["bills"])


def _to_read(bill: Bill) -> BillRead:
    return BillRead(
        id=bill.id,
        congress=bill.congress,
        bill_type=bill.bill_type,
        number=bill.number,
        title=bill.title,
        policy_area=bill.policy_area,
        sponsor_state=bill.sponsor_state,
        sponsor_district=bill.sponsor_district,
        sponsor_name=bill.sponsor_name,
        latest_action_text=bill.latest_action_text,
        latest_action_date=bill.latest_action_date,
        introduced_date=bill.introduced_date,
        url=bill.congress_gov_url_cached,
    )


@router.get("", response_model=list[BillRead])
def list_bills(
    topic: str | None = None,
    state: str | None = None,
    district: int | None = None,
    congress: int | None = None,
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_session),
) -> list[BillRead]:
    """Bills from the local sync cache, filterable by policy topic and
    sponsor state — filters congress.gov itself doesn't support server-side.
    Combined with `state`, `district` approximates "your delegation": a
    House bill must match the district's Representative, while any Senate
    bill from that state matches regardless of district (Senators
    represent the whole state, not a single district)."""
    query = select(Bill)
    if topic:
        query = query.where(Bill.policy_area == topic)
    if state:
        query = query.where(Bill.sponsor_state == state.upper())
    if district is not None:
        query = query.where(
            or_(Bill.bill_type.not_in(HOUSE_BILL_TYPES), Bill.sponsor_district == district)
        )
    if congress:
        query = query.where(Bill.congress == congress)
    query = query.order_by(Bill.update_date.desc()).offset(offset).limit(limit)

    bills = session.exec(query).all()
    return [_to_read(b) for b in bills]


@router.get("/stats", response_model=dict[str, int])
def get_stats(session: Session = Depends(get_session)) -> dict[str, int]:
    """Real counts from the synced cache — used on the landing page so it
    never shows a made-up number."""
    total_bills = session.exec(select(func.count()).select_from(Bill)).one()
    total_topics = session.exec(
        select(func.count(func.distinct(Bill.policy_area))).where(Bill.policy_area.is_not(None))
    ).one()
    total_states = session.exec(
        select(func.count(func.distinct(Bill.sponsor_state))).where(Bill.sponsor_state.is_not(None))
    ).one()
    return {"total_bills": total_bills, "total_topics": total_topics, "total_states": total_states}


@router.get("/topics", response_model=list[str])
def list_topics(session: Session = Depends(get_session)) -> list[str]:
    """Distinct policy areas currently present in the synced cache, for filter UI."""
    query = select(Bill.policy_area).where(Bill.policy_area.is_not(None)).distinct()
    return sorted(t for t in session.exec(query).all() if t)


@router.get("/{bill_id}/summary", response_model=BillSummaryRead)
async def get_bill_summary(
    bill_id: str,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> BillSummaryRead:
    """A 1-2 sentence plain-language summary generated from the bill's real
    text, citing the section(s) it's drawn from. Cached after first
    generation; regenerated only if the bill's text changes."""
    try:
        return await get_or_create_bill_summary(bill_id, session, settings)
    except BillNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except BillNotSectionedError as exc:
        # Permanent, not transient — e.g. a resolution with no "SEC."
        # structure. 422 so the frontend can tell this apart from a
        # temporary outage and not suggest retrying.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (CongressAPIError, BillTextError, BillSummarizerError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/{bill_id}/impact", response_model=BillImpactEstimateRead)
async def get_bill_impact(
    bill_id: str,
    profile_id: str,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> BillImpactEstimateRead:
    """Which provisions of this bill plausibly apply to the given saved
    profile's household, grounded strictly in the bill's real text — never
    a fabricated dollar figure or section citation."""
    try:
        return await get_or_create_impact_estimate(bill_id, profile_id, session, settings)
    except BillNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except BillNotSectionedError as exc:
        # Permanent, not transient — see the matching comment on the
        # /summary route above.
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (CongressAPIError, BillTextError, GroqAPIKeyMissingError, ImpactEstimatorError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/sync")
async def trigger_sync(
    congress: int = 119,
    max_bills: int = 50,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, int]:
    """Pull the latest bills from congress.gov into the local cache."""
    try:
        async with CongressGovClient(settings) as client:
            synced = await sync_bills(client, session, congress=congress, max_bills=max_bills)
    except CongressAPIError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"synced": synced}
