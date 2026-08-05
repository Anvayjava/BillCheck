from sqlmodel import Session

from app.schemas.bill import Bill, congress_gov_url
from app.services.congress_client import CongressGovClient


async def sync_bills(
    client: CongressGovClient,
    session: Session,
    *,
    congress: int,
    max_bills: int = 50,
    page_size: int = 20,
) -> int:
    """Pull the most recently updated bills for `congress` from congress.gov
    and upsert them into the local cache, enriched with per-bill detail
    (policyArea, sponsor state) that the list endpoint doesn't include.

    Returns the number of bills synced.
    """
    synced = 0
    offset = 0

    while synced < max_bills:
        remaining = max_bills - synced
        page = await client.list_bills(congress, offset=offset, limit=min(page_size, remaining))
        if not page:
            break

        for item in page:
            bill_type = item["type"].lower()
            number = item["number"]
            detail = await client.get_bill_detail(congress, bill_type, number)

            sponsors = detail.get("sponsors") or []
            sponsor = sponsors[0] if sponsors else {}
            latest_action = detail.get("latestAction") or {}
            policy_area = detail.get("policyArea") or {}

            bill = Bill(
                id=f"{congress}-{bill_type}-{number}",
                congress=congress,
                bill_type=bill_type,
                number=number,
                title=detail.get("title") or item.get("title", ""),
                policy_area=policy_area.get("name"),
                sponsor_state=sponsor.get("state"),
                sponsor_district=sponsor.get("district"),
                sponsor_name=sponsor.get("fullName"),
                latest_action_text=latest_action.get("text"),
                latest_action_date=latest_action.get("actionDate"),
                introduced_date=detail.get("introducedDate"),
                update_date=detail.get("updateDate"),
                congress_gov_url_cached=congress_gov_url(congress, bill_type, number),
            )
            session.merge(bill)
            synced += 1

        offset += len(page)
        session.commit()

    return synced
