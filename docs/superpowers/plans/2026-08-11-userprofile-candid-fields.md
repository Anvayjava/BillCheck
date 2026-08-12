# UserProfile Candid-Fields Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace billcheck's `UserProfile` fields (`income_range`, `filing_status`, `student_status`, `loan_status`) with Candid's onboarding field set (`housing_status`, `commute_method`, `has_children`, `age_bracket`, `household_income_bracket`), and update every backend consumer of those fields (impact estimator prompt, ballot budget personalization, profile API, tests) plus a minimal frontend field/step sync — no visual restyle in this plan.

**Architecture:** A one-time, idempotent database migration drops and recreates only the `userprofile` table (detected via a legacy-column marker) since the old columns are `NOT NULL` and billcheck has no Alembic. Every backend file that reads/writes the old field names gets updated to the new ones. The frontend wizard keeps its current plain-CSS presentation, just with new steps/fields/labels.

**Tech Stack:** FastAPI, SQLModel/SQLite, pytest, React 19 + TypeScript (Vite).

## Global Constraints

- New field values are Candid's exact enum strings (confirmed from source, not `CANDID.md`): `housing_status` = renter/owner/other; `commute_method` = drive/transit/bike_walk/wfh; `age_bracket` = under_25/25_34/35_49/50_64/65_plus; `household_income_bracket` = under_50k/50_100k/100_200k/over_200k.
- `zip_code`, `topic_interests`, `about_me` are unchanged.
- This migration wipes the local `userprofile` table — confirmed acceptable by the user (dev-only data, no production deployment yet).
- No visual/CSS changes in this plan — `ProfileForm.tsx` keeps its current `poll__*` class structure, only field names/labels/step count change.

---

## Task 1: New UserProfile schema

**Files:**
- Modify: `backend/app/schemas/user_profile.py`
- Test: `backend/tests/test_user_profile_schema.py`

**Interfaces:**
- Produces: `HousingStatus`, `CommuteMethod`, `AgeBracket`, `HouseholdIncomeBracket` (all `str, Enum`); `UserProfile(SQLModel, table=True)` with fields `id, zip_code, housing_status, commute_method, has_children, age_bracket, household_income_bracket, topic_interests_json, about_me, created_at, updated_at`; `UserProfileWrite`, `UserProfileRead`; `to_read(profile: UserProfile) -> UserProfileRead`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_user_profile_schema.py
from app.schemas.user_profile import UserProfile, UserProfileWrite, to_read


def test_user_profile_write_accepts_candid_field_set():
    write = UserProfileWrite(
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
        topic_interests=["Health"],
        about_me="",
    )
    assert write.housing_status.value == "renter"
    assert write.household_income_bracket.value == "50_100k"


def test_user_profile_write_rejects_unknown_housing_status():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        UserProfileWrite(
            zip_code="94105",
            housing_status="not_a_real_status",
            commute_method="transit",
            has_children=False,
            age_bracket="25_34",
            household_income_bracket="50_100k",
        )


def test_to_read_round_trips_new_fields():
    profile = UserProfile(
        zip_code="94105",
        housing_status="owner",
        commute_method="drive",
        has_children=True,
        age_bracket="35_49",
        household_income_bracket="100_200k",
        topic_interests_json="[\"Housing\"]",
    )
    read = to_read(profile)
    assert read.housing_status == "owner"
    assert read.has_children is True
    assert read.topic_interests == ["Housing"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_user_profile_schema.py -v`
Expected: FAIL — `UserProfileWrite` still requires `income_range`/`filing_status`/`student_status`/`loan_status`, not the new fields.

- [ ] **Step 3: Replace the schema**

```python
# backend/app/schemas/user_profile.py
import json
import re
import uuid
from datetime import UTC, datetime
from enum import Enum

from pydantic import field_validator
from sqlmodel import Field, SQLModel

ZIP_CODE_RE = re.compile(r"^\d{5}$")


class HousingStatus(str, Enum):
    renter = "renter"
    owner = "owner"
    other = "other"


class CommuteMethod(str, Enum):
    drive = "drive"
    transit = "transit"
    bike_walk = "bike_walk"
    wfh = "wfh"


class AgeBracket(str, Enum):
    under_25 = "under_25"
    age_25_34 = "25_34"
    age_35_49 = "35_49"
    age_50_64 = "50_64"
    age_65_plus = "65_plus"


class HouseholdIncomeBracket(str, Enum):
    under_50k = "under_50k"
    from_50k_to_100k = "50_100k"
    from_100k_to_200k = "100_200k"
    over_200k = "over_200k"


def _new_profile_id() -> str:
    return uuid.uuid4().hex


class UserProfile(SQLModel, table=True):
    """A saved user profile used to localize and personalize bill impact —
    ZIP maps to a district/state, the rest feeds the personalized impact
    estimate and topic-following feed. Field set matches Candid's
    onboarding fields exactly (housing/commute/children/age/income)."""

    id: str = Field(default_factory=_new_profile_id, primary_key=True)
    zip_code: str = Field(index=True)
    housing_status: str
    commute_method: str
    has_children: bool
    age_bracket: str
    household_income_bracket: str
    topic_interests_json: str = "[]"
    about_me: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserProfileWrite(SQLModel):
    """Shared input schema for create and update."""

    zip_code: str
    housing_status: HousingStatus
    commute_method: CommuteMethod
    has_children: bool
    age_bracket: AgeBracket
    household_income_bracket: HouseholdIncomeBracket
    topic_interests: list[str] = []
    about_me: str = ""

    @field_validator("zip_code")
    @classmethod
    def validate_zip_code(cls, value: str) -> str:
        if not ZIP_CODE_RE.match(value):
            raise ValueError("zip_code must be exactly 5 digits")
        return value


class UserProfileRead(SQLModel):
    id: str
    zip_code: str
    housing_status: str
    commute_method: str
    has_children: bool
    age_bracket: str
    household_income_bracket: str
    topic_interests: list[str]
    about_me: str
    created_at: datetime
    updated_at: datetime


def to_read(profile: UserProfile) -> UserProfileRead:
    return UserProfileRead(
        id=profile.id,
        zip_code=profile.zip_code,
        housing_status=profile.housing_status,
        commute_method=profile.commute_method,
        has_children=profile.has_children,
        age_bracket=profile.age_bracket,
        household_income_bracket=profile.household_income_bracket,
        topic_interests=json.loads(profile.topic_interests_json),
        about_me=profile.about_me or "",
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_user_profile_schema.py -v`
Expected: PASS (3 tests). Other test files (`test_user_profiles_api.py`, `test_impact_estimate_service.py`, `test_ballot_api.py`) will now fail — expected, fixed in Task 6.

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas/user_profile.py backend/tests/test_user_profile_schema.py
git commit -m "feat: migrate UserProfile schema to Candid's onboarding field set"
```

---

## Task 2: Database migration — drop and recreate legacy userprofile table

**Files:**
- Modify: `backend/app/core/database.py`
- Test: `backend/tests/test_database_migration.py`

**Interfaces:**
- Consumes: `UserProfile` from `app.schemas.user_profile` (Task 1)
- Produces: `_migrate_legacy_userprofile_table(engine_=engine) -> None`, called from `init_db()`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_database_migration.py
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel

from app.core.database import _migrate_legacy_userprofile_table
from app.schemas.user_profile import UserProfile


def _make_engine():
    return create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def test_drops_table_with_legacy_income_range_column():
    engine = _make_engine()
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE userprofile (id TEXT PRIMARY KEY, zip_code TEXT, income_range TEXT NOT NULL, "
            "filing_status TEXT NOT NULL, student_status TEXT NOT NULL, loan_status TEXT NOT NULL, "
            "topic_interests_json TEXT, about_me TEXT, created_at TEXT, updated_at TEXT)"
        )
        conn.commit()

    _migrate_legacy_userprofile_table(engine)

    with engine.connect() as conn:
        tables = {row[0] for row in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "userprofile" not in tables


def test_leaves_table_alone_when_no_legacy_column():
    engine = _make_engine()
    SQLModel.metadata.create_all(engine, tables=[UserProfile.__table__])

    _migrate_legacy_userprofile_table(engine)  # should not raise, should not drop

    with Session(engine) as session:
        profile = UserProfile(
            zip_code="94105",
            housing_status="renter",
            commute_method="transit",
            has_children=False,
            age_bracket="25_34",
            household_income_bracket="50_100k",
        )
        session.add(profile)
        session.commit()
        assert session.get(UserProfile, profile.id) is not None


def test_migration_then_create_all_allows_insert_with_new_fields():
    engine = _make_engine()
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE userprofile (id TEXT PRIMARY KEY, zip_code TEXT, income_range TEXT NOT NULL, "
            "filing_status TEXT NOT NULL, student_status TEXT NOT NULL, loan_status TEXT NOT NULL, "
            "topic_interests_json TEXT, about_me TEXT, created_at TEXT, updated_at TEXT)"
        )
        conn.commit()

    _migrate_legacy_userprofile_table(engine)
    SQLModel.metadata.create_all(engine, tables=[UserProfile.__table__])

    with Session(engine) as session:
        profile = UserProfile(
            zip_code="94105",
            housing_status="owner",
            commute_method="drive",
            has_children=True,
            age_bracket="35_49",
            household_income_bracket="100_200k",
        )
        session.add(profile)
        session.commit()
        assert session.get(UserProfile, profile.id) is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_database_migration.py -v`
Expected: FAIL with `ImportError: cannot import name '_migrate_legacy_userprofile_table'`

- [ ] **Step 3: Add the migration function to database.py**

Read the current file first — it already has `_ADDED_COLUMNS`/`_backfill_added_columns()`/`init_db()`. Add the new function above `init_db()` and call it first inside `init_db()`:

```python
_LEGACY_USERPROFILE_MARKER_COLUMN = "income_range"


def _migrate_legacy_userprofile_table(engine_=engine) -> None:
    """One-time migration: UserProfile's fields changed from
    (income_range, filing_status, student_status, loan_status) to Candid's
    field set (housing_status, commute_method, has_children, age_bracket,
    household_income_bracket). The old columns are NOT NULL on an
    already-created table, which would break every new insert under the
    new ORM shape — so if the legacy marker column is present, drop and
    let create_all recreate it fresh. Runs once; a no-op on every
    subsequent startup, and a no-op on a brand-new database that has no
    userprofile table yet."""
    if not str(engine_.url).startswith("sqlite"):
        return
    with engine_.connect() as conn:
        columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(userprofile)")}
        if _LEGACY_USERPROFILE_MARKER_COLUMN in columns:
            conn.exec_driver_sql("DROP TABLE userprofile")
            conn.commit()


def init_db() -> None:
    _migrate_legacy_userprofile_table()
    SQLModel.metadata.create_all(engine)
    _backfill_added_columns()
```

Note: `PRAGMA table_info(userprofile)` on a nonexistent table returns zero rows (not an error) in SQLite, so this is safe to call unconditionally before `create_all`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_database_migration.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Apply the migration to the real local dev database**

Run: `cd backend && source venv/bin/activate && python -c "from app.core.database import init_db; init_db()"`
Expected: no output on success. This drops the real local `userprofile` table (if it has the legacy shape) and recreates it with the new schema — confirmed acceptable by the user.

- [ ] **Step 6: Commit**

```bash
git add backend/app/core/database.py backend/tests/test_database_migration.py
git commit -m "feat: add one-time migration dropping legacy userprofile table shape"
```

---

## Task 3: Update ballot budget prediction income coefficients

**Files:**
- Modify: `backend/app/services/ballot_budget_predict.py`
- Modify: `backend/tests/test_ballot_budget_predict.py`

**Interfaces:**
- Produces: `INCOME_COEFFICIENTS` keyed by `under_50k, 50_100k, 100_200k, over_200k` instead of the old 7-bucket scheme

- [ ] **Step 1: Add a failing test for the new bucket keys**

Add to `backend/tests/test_ballot_budget_predict.py`:

```python
def test_income_coefficients_use_candid_bucket_keys():
    from app.services.ballot_budget_predict import INCOME_COEFFICIENTS

    assert set(INCOME_COEFFICIENTS.keys()) == {"under_50k", "50_100k", "100_200k", "over_200k"}
    assert INCOME_COEFFICIENTS["under_50k"] < INCOME_COEFFICIENTS["over_200k"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_ballot_budget_predict.py::test_income_coefficients_use_candid_bucket_keys -v`
Expected: FAIL — current keys are `under_25k, 25k_to_50k, 50k_to_75k, 75k_to_100k, 100k_to_150k, 150k_to_250k, over_250k`

- [ ] **Step 3: Replace INCOME_COEFFICIENTS**

In `backend/app/services/ballot_budget_predict.py`, replace:

```python
INCOME_COEFFICIENTS = {"under_25k": 0.85, "25k_to_50k": 0.9, "50k_to_75k": 1.0, "75k_to_100k": 1.05, "100k_to_150k": 1.2, "150k_to_250k": 1.35, "over_250k": 1.45}
```

with:

```python
INCOME_COEFFICIENTS = {
    "under_50k": 0.85,
    "50_100k": 1.0,
    "100_200k": 1.2,
    "over_200k": 1.45,
}
```

`RENTER_OWNER_COEFFICIENTS` is unchanged — it's already keyed by `renter/owner/other`, matching `HousingStatus` exactly.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_ballot_budget_predict.py -v`
Expected: PASS (all tests, including the new one)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_budget_predict.py backend/tests/test_ballot_budget_predict.py
git commit -m "feat: update ballot budget income coefficients to Candid's bucket scheme"
```

---

## Task 4: Rewrite impact estimator prompt for new fields

**Files:**
- Modify: `backend/app/services/impact_estimator.py`
- Modify: `backend/tests/test_impact_estimate_service.py` (field values only, see Task 6)
- Test: `backend/tests/test_impact_estimator_prompt.py`

**Interfaces:**
- Consumes: `UserProfileRead` (Task 1) with new field names
- Produces: `_profile_to_prompt(profile: UserProfileRead) -> str` reflecting the new fields

- [ ] **Step 1: Write a failing test asserting the new fields appear in the prompt**

```python
# backend/tests/test_impact_estimator_prompt.py
from app.schemas.user_profile import UserProfileRead
from app.services.impact_estimator import _profile_to_prompt
from datetime import UTC, datetime


def _profile(**overrides) -> UserProfileRead:
    defaults = dict(
        id="p1",
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=True,
        age_bracket="25_34",
        household_income_bracket="50_100k",
        topic_interests=["Housing"],
        about_me="",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    defaults.update(overrides)
    return UserProfileRead(**defaults)


def test_prompt_includes_housing_and_commute_and_children():
    text = _profile_to_prompt(_profile())
    assert "renter" in text.lower()
    assert "transit" in text.lower()
    assert "has children: true" in text.lower() or "children: yes" in text.lower()


def test_prompt_no_longer_references_filing_or_loan_status():
    text = _profile_to_prompt(_profile())
    assert "filing status" not in text.lower()
    assert "student loan" not in text.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_impact_estimator_prompt.py -v`
Expected: FAIL — `_profile_to_prompt` currently references `profile.filing_status` etc., which no longer exist on `UserProfileRead`, so this raises `AttributeError` before assertions even run.

- [ ] **Step 3: Rewrite `_profile_to_prompt` and the system prompt's rule #1**

In `backend/app/services/impact_estimator.py`, delete `_INCOME_LABELS` (was keyed to the old 7-bucket scheme) and replace with a 4-bucket version; rewrite `_profile_to_prompt`:

```python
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
```

Update `SYSTEM_PROMPT` rule #1 (find the line starting `"1. Identify only provisions that plausibly apply..."`) to:

```python
    "1. Identify only provisions that plausibly apply to someone with this "
    "profile — e.g. a renter/owner-specific provision, a commute or "
    "transit provision, a childcare-related provision, an age-bracket "
    "program like a senior or youth benefit, an income-threshold "
    "provision. Do not force a match if nothing applies.\n"
```

Everything else in the file (rules 2-7, `ImpactPoint`, `ImpactEstimateResult`, `_find_fabricated_dollar_amount`, `ImpactEstimator.estimate()`) is unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_impact_estimator_prompt.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/impact_estimator.py backend/tests/test_impact_estimator_prompt.py
git commit -m "feat: rewrite impact estimator prompt for Candid's profile fields"
```

---

## Task 5: Fix field references in profile API and ballot API router

**Files:**
- Modify: `backend/app/api/user_profiles.py`
- Modify: `backend/app/api/ballot.py`

**Interfaces:**
- Consumes: `UserProfileWrite`, `UserProfile` (Task 1), `personalize_shift` (Task 3, signature unchanged)

- [ ] **Step 1: Update user_profiles.py's field references**

In `backend/app/api/user_profiles.py`, `create_profile()`, replace:

```python
    profile = UserProfile(
        zip_code=payload.zip_code,
        income_range=payload.income_range.value,
        filing_status=payload.filing_status.value,
        student_status=payload.student_status.value,
        loan_status=payload.loan_status.value,
        topic_interests_json=json.dumps(payload.topic_interests),
        about_me=payload.about_me or None,
    )
```

with:

```python
    profile = UserProfile(
        zip_code=payload.zip_code,
        housing_status=payload.housing_status.value,
        commute_method=payload.commute_method.value,
        has_children=payload.has_children,
        age_bracket=payload.age_bracket.value,
        household_income_bracket=payload.household_income_bracket.value,
        topic_interests_json=json.dumps(payload.topic_interests),
        about_me=payload.about_me or None,
    )
```

In `update_profile()`, replace:

```python
    profile.zip_code = payload.zip_code
    profile.income_range = payload.income_range.value
    profile.filing_status = payload.filing_status.value
    profile.student_status = payload.student_status.value
    profile.loan_status = payload.loan_status.value
    profile.topic_interests_json = json.dumps(payload.topic_interests)
    profile.about_me = payload.about_me or None
    profile.updated_at = datetime.now(UTC)
```

with:

```python
    profile.zip_code = payload.zip_code
    profile.housing_status = payload.housing_status.value
    profile.commute_method = payload.commute_method.value
    profile.has_children = payload.has_children
    profile.age_bracket = payload.age_bracket.value
    profile.household_income_bracket = payload.household_income_bracket.value
    profile.topic_interests_json = json.dumps(payload.topic_interests)
    profile.about_me = payload.about_me or None
    profile.updated_at = datetime.now(UTC)
```

- [ ] **Step 2: Update ballot.py's personalize_shift call**

In `backend/app/api/ballot.py`, `explain_measure()`, find the `personalize_shift(...)` call inside the `budget_shifts` list comprehension and change the last argument from `profile.income_range` to `profile.household_income_bracket`.

- [ ] **Step 3: Verify both files import and the app starts cleanly**

Run: `cd backend && source venv/bin/activate && python -c "from app.main import app; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/user_profiles.py backend/app/api/ballot.py
git commit -m "fix: update profile API and ballot router to Candid's profile fields"
```

---

## Task 6: Update existing test fixtures to new field values

**Files:**
- Modify: `backend/tests/test_user_profiles_api.py`
- Modify: `backend/tests/test_impact_estimate_service.py`
- Modify: `backend/tests/test_ballot_api.py`

**Interfaces:**
- Consumes: the new `UserProfile`/`UserProfileWrite` field names (Task 1)

- [ ] **Step 1: Update test_user_profiles_api.py's VALID_PROFILE and assertions**

Replace the top of the file:

```python
VALID_PROFILE = {
    "zip_code": "94105",
    "housing_status": "renter",
    "commute_method": "transit",
    "has_children": False,
    "age_bracket": "25_34",
    "household_income_bracket": "50_100k",
    "topic_interests": ["Health", "Environment"],
}
```

Update `test_create_profile_returns_id_and_echoes_fields` to assert the new fields:

```python
def test_create_profile_returns_id_and_echoes_fields(client):
    response = client.post("/api/profiles", json=VALID_PROFILE)

    assert response.status_code == 201
    body = response.json()
    assert body["id"]
    assert body["zip_code"] == "94105"
    assert body["housing_status"] == "renter"
    assert body["commute_method"] == "transit"
    assert body["has_children"] is False
    assert body["age_bracket"] == "25_34"
    assert body["household_income_bracket"] == "50_100k"
    assert body["topic_interests"] == ["Health", "Environment"]
    assert body["created_at"]
    assert body["updated_at"]
```

Rename `test_create_profile_rejects_invalid_filing_status` to `test_create_profile_rejects_invalid_housing_status` and update its body:

```python
def test_create_profile_rejects_invalid_housing_status(client):
    response = client.post("/api/profiles", json={**VALID_PROFILE, "housing_status": "not_a_real_status"})
    assert response.status_code == 422
```

The remaining tests (`rejects_invalid_zip_code`, `defaults_topic_interests_to_empty_list`, `get_profile_*`, `update_profile_*`) already reference `VALID_PROFILE` generically and need no further changes beyond the dict update above.

- [ ] **Step 2: Update test_impact_estimate_service.py's UserProfile construction**

Find the `UserProfile(...)` construction (around line 73) and replace the old fields:

```python
    profile = UserProfile(
        zip_code="94105",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
```

(keep whatever other lines/fields follow it unchanged — only the four old field lines are replaced with these five new ones).

- [ ] **Step 3: Update test_ballot_api.py's UserProfile construction**

In `test_explain_returns_404_for_unknown_profile`, replace:

```python
    profile = UserProfile(
        zip_code="94601",
        income_range="50k_to_75k",
        filing_status="single",
        student_status="not_a_student",
        loan_status="no_loans",
    )
```

with:

```python
    profile = UserProfile(
        zip_code="94601",
        housing_status="renter",
        commute_method="transit",
        has_children=False,
        age_bracket="25_34",
        household_income_bracket="50_100k",
    )
```

- [ ] **Step 4: Run the full backend test suite**

Run: `cd backend && source venv/bin/activate && pytest -v`
Expected: all tests pass (no failures, no errors) — this confirms Tasks 1-6 are internally consistent.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_user_profiles_api.py backend/tests/test_impact_estimate_service.py backend/tests/test_ballot_api.py
git commit -m "test: update profile field fixtures across test suite to Candid's field set"
```

---

## Task 7: Frontend types sync

**Files:**
- Modify: `frontend/src/types/userProfile.ts`

**Interfaces:**
- Produces: `HousingStatus`, `CommuteMethod`, `AgeBracket`, `HouseholdIncomeBracket` types + `*_LABELS` records; `UserProfileWrite`, `UserProfile` interfaces with new fields

- [ ] **Step 1: Replace the file**

```typescript
// frontend/src/types/userProfile.ts
export type HousingStatus = "renter" | "owner" | "other";

export type CommuteMethod = "drive" | "transit" | "bike_walk" | "wfh";

export type AgeBracket = "under_25" | "25_34" | "35_49" | "50_64" | "65_plus";

export type HouseholdIncomeBracket = "under_50k" | "50_100k" | "100_200k" | "over_200k";

export const HOUSING_STATUS_LABELS: Record<HousingStatus, string> = {
  renter: "Renter",
  owner: "Homeowner",
  other: "Other",
};

export const COMMUTE_METHOD_LABELS: Record<CommuteMethod, string> = {
  drive: "I drive",
  transit: "I take public transit",
  bike_walk: "I bike or walk",
  wfh: "I work from home",
};

export const AGE_BRACKET_LABELS: Record<AgeBracket, string> = {
  under_25: "Under 25",
  "25_34": "25–34",
  "35_49": "35–49",
  "50_64": "50–64",
  "65_plus": "65+",
};

export const HOUSEHOLD_INCOME_BRACKET_LABELS: Record<HouseholdIncomeBracket, string> = {
  under_50k: "Under $50,000",
  "50_100k": "$50,000 – $100,000",
  "100_200k": "$100,000 – $200,000",
  over_200k: "Over $200,000",
};

export interface UserProfileWrite {
  zip_code: string;
  housing_status: HousingStatus;
  commute_method: CommuteMethod;
  has_children: boolean;
  age_bracket: AgeBracket;
  household_income_bracket: HouseholdIncomeBracket;
  topic_interests: string[];
  about_me: string;
}

export interface UserProfile extends UserProfileWrite {
  id: string;
  created_at: string;
  updated_at: string;
}
```

- [ ] **Step 2: Verify it type-checks in isolation**

Run: `cd frontend && npx tsc -b 2>&1 | grep userProfile.ts || echo "no errors in userProfile.ts"`
Expected: `no errors in userProfile.ts` (errors will appear in `ProfileForm.tsx`, which still references the old types until Task 8 — that's expected)

- [ ] **Step 3: Commit**

```bash
git add frontend/src/types/userProfile.ts
git commit -m "feat: update frontend UserProfile types to Candid's field set"
```

---

## Task 8: ProfileForm field/step sync

**Files:**
- Modify: `frontend/src/components/ProfileForm.tsx`

**Interfaces:**
- Consumes: types/labels from Task 7

- [ ] **Step 1: Update imports, EMPTY_FORM, and STEPS**

Replace the import block:

```typescript
import {
  AGE_BRACKET_LABELS,
  COMMUTE_METHOD_LABELS,
  HOUSEHOLD_INCOME_BRACKET_LABELS,
  HOUSING_STATUS_LABELS,
  type AgeBracket,
  type CommuteMethod,
  type HousingStatus,
  type HouseholdIncomeBracket,
  type UserProfileWrite,
} from "../types/userProfile";
```

Replace `EMPTY_FORM` and `STEPS`:

```typescript
const EMPTY_FORM: UserProfileWrite = {
  zip_code: "",
  housing_status: "renter",
  commute_method: "transit",
  has_children: false,
  age_bracket: "25_34",
  household_income_bracket: "under_50k",
  topic_interests: [],
  about_me: "",
};

const STEPS = ["about", "zip", "housing", "commute", "children", "age", "income", "topics"] as const;
type StepKey = (typeof STEPS)[number];
```

- [ ] **Step 2: Update the `load()` effect's setForm call**

Find the `setForm({...})` call inside the stored-profile-load branch and replace its field list:

```typescript
          setForm({
            zip_code: profile.zip_code,
            housing_status: profile.housing_status,
            commute_method: profile.commute_method,
            has_children: profile.has_children,
            age_bracket: profile.age_bracket,
            household_income_bracket: profile.household_income_bracket,
            topic_interests: profile.topic_interests,
            about_me: profile.about_me,
          });
```

- [ ] **Step 3: Update the review-mode `<dl>` rows**

Replace the four old rows (Income range / Filing status / Student status / Student loans) with:

```tsx
              <div className="profile-review__row">
                <dt>Housing</dt>
                <dd>{HOUSING_STATUS_LABELS[form.housing_status]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Commute</dt>
                <dd>{COMMUTE_METHOD_LABELS[form.commute_method]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Children</dt>
                <dd>{form.has_children ? "Yes" : "No"}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Age</dt>
                <dd>{AGE_BRACKET_LABELS[form.age_bracket]}</dd>
              </div>
              <div className="profile-review__row">
                <dt>Household income</dt>
                <dd>{HOUSEHOLD_INCOME_BRACKET_LABELS[form.household_income_bracket]}</dd>
              </div>
```

- [ ] **Step 4: Replace the four old wizard step blocks with five new ones**

Delete the `step === "income"`, `step === "filing"`, `step === "student"`, `step === "loans"` blocks entirely. Insert these five in their place (same position, right after the `step === "zip"` block):

```tsx
        {step === "housing" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Do you rent or own your home?</h2>
            <div className="poll__options">
              {Object.entries(HOUSING_STATUS_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.housing_status === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("housing_status", value as HousingStatus)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "commute" && (
          <div className="poll__question-block">
            <h2 className="poll__question">How do you usually get around?</h2>
            <div className="poll__options">
              {Object.entries(COMMUTE_METHOD_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.commute_method === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("commute_method", value as CommuteMethod)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "children" && (
          <div className="poll__question-block">
            <h2 className="poll__question">Do you have children?</h2>
            <div className="poll__options">
              <button
                type="button"
                className={`poll__option ${form.has_children ? "poll__option--selected" : ""}`}
                onClick={() => selectSingleChoice("has_children", true)}
              >
                Yes
              </button>
              <button
                type="button"
                className={`poll__option ${!form.has_children ? "poll__option--selected" : ""}`}
                onClick={() => selectSingleChoice("has_children", false)}
              >
                No
              </button>
            </div>
          </div>
        )}

        {step === "age" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your age bracket?</h2>
            <div className="poll__options">
              {Object.entries(AGE_BRACKET_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.age_bracket === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("age_bracket", value as AgeBracket)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        {step === "income" && (
          <div className="poll__question-block">
            <h2 className="poll__question">What's your household income range?</h2>
            <div className="poll__options">
              {Object.entries(HOUSEHOLD_INCOME_BRACKET_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`poll__option ${form.household_income_bracket === value ? "poll__option--selected" : ""}`}
                  onClick={() => selectSingleChoice("household_income_bracket", value as HouseholdIncomeBracket)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}
```

- [ ] **Step 5: Verify type-check passes**

Run: `cd frontend && npx tsc -b`
Expected: no errors

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/ProfileForm.tsx
git commit -m "feat: sync ProfileForm wizard to Candid's profile fields"
```

---

## Task 9: Full verification

**Files:** none (verification only)

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && source venv/bin/activate && pytest -v`
Expected: all tests pass, including the new `test_user_profile_schema.py`, `test_database_migration.py`, `test_impact_estimator_prompt.py`, and the updated `test_user_profiles_api.py`/`test_impact_estimate_service.py`/`test_ballot_api.py`.

- [ ] **Step 2: Run frontend build**

Run: `cd frontend && npm run build`
Expected: builds successfully.

- [ ] **Step 3: Restart both dev servers**

If the backend/frontend dev servers from the previous session are still running, they need a restart to pick up the schema change (in particular, `uvicorn --reload` does NOT re-run `init_db()` on a code reload, only on process start):

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN 2>/dev/null   # find the PID, kill it
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000
```

Frontend (Vite hot-reloads automatically, no restart needed unless it's not already running):

```bash
cd frontend && npm run dev
```

- [ ] **Step 4: Manual check in browser**

Open the frontend, go to "My ballot," go through onboarding — should see the new 8-step wizard (about/zip/housing/commute/children/age/income/topics) instead of the old one, and submitting should succeed (POST to `/api/profiles` with the new field shape).

No commit for this task — verification only. Report the localhost link back to the user.

---

## Self-Review Notes

- **Spec coverage:** New enums/schema (Task 1), DB migration (Task 2), `ballot_budget_predict.py` (Task 3), `impact_estimator.py` (Task 4), `user_profiles.py` + `ballot.py` field references (Task 5, includes the `user_profiles.py` field-name fix the design spec didn't explicitly call out by file but is required for the app to function), three test file updates (Task 6), frontend types (Task 7), `ProfileForm.tsx` (Task 8), end-to-end verification (Task 9).
- **Gap found and fixed during planning:** the design spec didn't explicitly list `app/api/user_profiles.py` as a file to modify, but it hardcodes the old field names in both `create_profile()` and `update_profile()` — confirmed by reading the file directly. Added as Task 5 alongside the `ballot.py` fix, since both are "field reference" fixes with no new business logic.
- **Type consistency:** `HousingStatus`/`CommuteMethod`/`AgeBracket`/`HouseholdIncomeBracket` enum values match exactly between the backend Python enums (Task 1) and frontend TypeScript types (Task 7). `personalize_shift`'s call site (Task 5) passes `household_income_bracket`, matching `INCOME_COEFFICIENTS`'s new keys (Task 3).
- **Placeholder scan:** no TBD/TODO, no "similar to Task N" — every step has real code.
