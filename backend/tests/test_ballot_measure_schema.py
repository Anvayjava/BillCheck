from app.schemas.ballot_measure import TOPICS, CATEGORY_IMPACT, Measure, BallotMeasure


def test_topics_cover_all_category_impact_keys():
    topic_ids = {t.id for t in TOPICS}
    # every topic must have a defined dollar-impact bucket
    assert topic_ids <= set(CATEGORY_IMPACT.keys())


def test_measure_round_trips_from_ballot_measure_row():
    row = BallotMeasure(
        id="ca-ab-1234-2025",
        title="Affordable Housing Act",
        summary="Requires cities to zone more affordable units.",
        full_text="SEC. 1. ...",
        category="housing",
        state="CA",
        jurisdiction="state",
        source_url="https://example.com",
    )
    measure = Measure(
        measure_id=row.id,
        title=row.title,
        summary=row.summary,
        category=row.category,
        personal_annual_usd=CATEGORY_IMPACT[row.category],
    )
    assert measure.personal_annual_usd == -200.0
