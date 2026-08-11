"""Predicts state-wide and personal household budget impact for a ballot
measure, using a pre-trained Ridge regression (app/ml_models/
budget_regressor.pkl) scaled by how relevant the measure's text actually
is to each spending category.

The model expects 16 one-hot + time-series features (see
`model.feature_names_in_`): cat_*, jur_*, reg_*, year_norm, lag_1,
rolling_3yr, budget_log. This is the model's *real* trained feature
schema, discovered by inspecting the pickle directly — it does not match
the simplified 3-feature version Candid's checked-in ml/predict.py code
implies (that code would raise `X has 3 features, but Ridge is expecting
16 features`). budget_historical.csv (also copied from Candid) is the
real source of the lag/rolling/budget_log values and covers all 50
states at "state" jurisdiction only — 2015-2023."""

import csv
import os
import pickle
import re

from app.schemas.ballot_explain import BudgetShift

_DIR = os.path.dirname(__file__)
MODEL_PATH = os.path.join(_DIR, "..", "ml_models", "budget_regressor.pkl")
HISTORICAL_CSV_PATH = os.path.join(_DIR, "..", "ml_models", "budget_historical.csv")

CATEGORIES = ["housing", "education", "transportation", "public_safety", "environment"]

# US Census Bureau's 4-region breakdown, for the model's reg_* one-hot features.
REGION_BY_STATE: dict[str, str] = {
    "CT": "northeast", "ME": "northeast", "MA": "northeast", "NH": "northeast", "RI": "northeast",
    "VT": "northeast", "NJ": "northeast", "NY": "northeast", "PA": "northeast",
    "IL": "midwest", "IN": "midwest", "MI": "midwest", "OH": "midwest", "WI": "midwest",
    "IA": "midwest", "KS": "midwest", "MN": "midwest", "MO": "midwest", "NE": "midwest",
    "ND": "midwest", "SD": "midwest",
    "DE": "south", "FL": "south", "GA": "south", "MD": "south", "NC": "south", "SC": "south",
    "VA": "south", "WV": "south", "AL": "south", "KY": "south", "MS": "south", "TN": "south",
    "AR": "south", "LA": "south", "OK": "south", "TX": "south", "DC": "south",
    "AZ": "west", "CO": "west", "ID": "west", "MT": "west", "NV": "west", "NM": "west",
    "UT": "west", "WY": "west", "AK": "west", "CA": "west", "HI": "west", "OR": "west", "WA": "west",
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "housing": ["housing", "rent", "tenant", "affordable", "eviction", "mortgage", "homelessness", "shelter", "dwelling", "residential"],
    "education": ["education", "school", "student", "teacher", "classroom", "curriculum", "college", "university", "learning", "literacy"],
    "transportation": ["transportation", "transit", "highway", "road", "bus", "rail", "commute", "infrastructure", "bridge", "traffic"],
    "public_safety": ["safety", "police", "fire", "emergency", "crime", "law enforcement", "911", "officer", "patrol", "security"],
    "environment": ["environment", "climate", "pollution", "clean energy", "carbon", "water", "air quality", "conservation", "renewable", "emission"],
}

DELTA_PCT_MIN = -8.0
DELTA_PCT_MAX = 8.0

INCOME_COEFFICIENTS = {"under_25k": 0.85, "25k_to_50k": 0.9, "50k_to_75k": 1.0, "75k_to_100k": 1.05, "100k_to_150k": 1.2, "150k_to_250k": 1.35, "over_250k": 1.45}
RENTER_OWNER_COEFFICIENTS = {
    "housing": {"renter": 1.6, "owner": 0.4, "other": 1.0},
    "education": {"renter": 0.9, "owner": 1.1, "other": 1.0},
    "transportation": {"renter": 1.2, "owner": 0.8, "other": 1.0},
    "public_safety": {"renter": 1.0, "owner": 1.0, "other": 1.0},
    "environment": {"renter": 1.1, "owner": 0.9, "other": 1.0},
}

_FEATURE_ORDER = [
    "cat_housing", "cat_education", "cat_transportation", "cat_public_safety", "cat_environment",
    "jur_city", "jur_county", "jur_state",
    "reg_northeast", "reg_midwest", "reg_south", "reg_west",
    "year_norm", "lag_1", "rolling_3yr", "budget_log",
]

_model_data = None
_historical_lookup: dict[tuple[str, str], dict] | None = None
_year_min: int | None = None
_year_max: int | None = None


def _load_model():
    global _model_data
    if _model_data is None:
        with open(MODEL_PATH, "rb") as f:
            _model_data = pickle.load(f)
    return _model_data


def _load_historical() -> dict[tuple[str, str], dict]:
    global _historical_lookup, _year_min, _year_max
    if _historical_lookup is not None:
        return _historical_lookup

    lookup: dict[tuple[str, str], dict] = {}
    years: list[int] = []
    with open(HISTORICAL_CSV_PATH) as f:
        for row in csv.DictReader(f):
            year = int(row["year"])
            years.append(year)
            key = (row["state"], row["category"])
            existing = lookup.get(key)
            if existing is None or year > existing["year"]:
                lookup[key] = {
                    "year": year,
                    "budget_usd": float(row["budget_usd"]),
                    "lag_1": float(row["lag_1"]),
                    "rolling_3yr": float(row["rolling_3yr"]),
                    "budget_log": float(row["budget_log"]),
                }

    _historical_lookup = lookup
    _year_min, _year_max = min(years), max(years)
    return lookup


def _relevance_scores(measure_text: str) -> dict[str, float]:
    if not measure_text:
        return {cat: 1.0 for cat in CATEGORIES}
    text = measure_text.lower()
    scores = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if re.search(r"\b" + re.escape(kw) + r"\b", text))
        scores[cat] = min(hits / 3.0, 1.0)
    if max(scores.values()) == 0.0:
        return {cat: 0.1 for cat in CATEGORIES}
    return scores


def _make_features(category: str, state: str, historical_row: dict) -> list[list[float]]:
    region = REGION_BY_STATE.get(state, "west")
    year_norm = 1.0 if _year_max == _year_min else (historical_row["year"] - _year_min) / (_year_max - _year_min)
    values = {
        "cat_housing": 1.0 if category == "housing" else 0.0,
        "cat_education": 1.0 if category == "education" else 0.0,
        "cat_transportation": 1.0 if category == "transportation" else 0.0,
        "cat_public_safety": 1.0 if category == "public_safety" else 0.0,
        "cat_environment": 1.0 if category == "environment" else 0.0,
        "jur_city": 0.0,
        "jur_county": 0.0,
        "jur_state": 1.0,
        "reg_northeast": 1.0 if region == "northeast" else 0.0,
        "reg_midwest": 1.0 if region == "midwest" else 0.0,
        "reg_south": 1.0 if region == "south" else 0.0,
        "reg_west": 1.0 if region == "west" else 0.0,
        "year_norm": year_norm,
        "lag_1": historical_row["lag_1"],
        "rolling_3yr": historical_row["rolling_3yr"],
        "budget_log": historical_row["budget_log"],
    }
    return [[values[f] for f in _FEATURE_ORDER]]


def personalize_shift(delta_pct: float, base_usd: float, category: str, housing_status: str, income_bracket: str) -> float:
    income_mult = INCOME_COEFFICIENTS.get(income_bracket, 1.0)
    housing_mult = RENTER_OWNER_COEFFICIENTS.get(category, {}).get(housing_status, 1.0)
    annual_share = base_usd * (delta_pct / 100) * income_mult * housing_mult / 300_000
    return round(annual_share, 2)


def predict_budget_shifts(measure_id: str, state: str = "CA", measure_text: str = "") -> list[BudgetShift]:
    historical = _load_historical()
    relevance = _relevance_scores(measure_text)

    try:
        data = _load_model()
        model = data["model"]
        use_model = True
    except FileNotFoundError:
        use_model = False

    shifts = []
    for cat in CATEGORIES:
        row = historical.get((state, cat)) or historical.get(("CA", cat))
        base_usd = row["budget_usd"] if row else 500_000_000.0

        if use_model and row is not None:
            raw_delta = float(model.predict(_make_features(cat, state, row))[0])
        else:
            raw_delta = 0.0

        rel = relevance.get(cat, 0.0)
        delta_pct = max(DELTA_PCT_MIN, min(DELTA_PCT_MAX, raw_delta * rel))
        delta_pct = round(delta_pct, 2)
        delta_usd = round(base_usd * delta_pct / 100)

        shifts.append(
            BudgetShift(
                category=cat,
                delta_pct=delta_pct,
                delta_usd=delta_usd,
                personal_annual_usd=0.0,  # personalized separately, see personalize_shift()
            )
        )

    return shifts


def get_model_r2() -> float:
    try:
        return _load_model().get("r2", 0.0)
    except FileNotFoundError:
        return 0.0
