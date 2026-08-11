from app.services.ballot_budget_predict import predict_budget_shifts, CATEGORIES


def test_returns_one_shift_per_category():
    shifts = predict_budget_shifts("test-1", state="CA", measure_text="")
    assert {s.category for s in shifts} == set(CATEGORIES)


def test_irrelevant_category_shrinks_toward_zero():
    # Text mentions only housing keywords — transportation shift should be
    # clamped near zero regardless of the model's raw prediction, since the
    # keyword-relevance gate scales it down.
    shifts = predict_budget_shifts(
        "test-2", state="CA", measure_text="This bill affects rent and tenant eviction protections."
    )
    transport = next(s for s in shifts if s.category == "transportation")
    assert abs(transport.delta_pct) <= 1.0


def test_delta_pct_is_clamped_to_range():
    shifts = predict_budget_shifts("test-3", state="CA", measure_text="housing rent tenant affordable")
    for s in shifts:
        assert -8.0 <= s.delta_pct <= 8.0


def test_income_coefficients_use_candid_bucket_keys():
    from app.services.ballot_budget_predict import INCOME_COEFFICIENTS

    assert set(INCOME_COEFFICIENTS.keys()) == {"under_50k", "50_100k", "100_200k", "over_200k"}
    assert INCOME_COEFFICIENTS["under_50k"] < INCOME_COEFFICIENTS["over_200k"]
