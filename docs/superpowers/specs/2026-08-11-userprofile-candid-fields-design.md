# Phase A: UserProfile Schema Migration to Candid's Fields — Design Spec

Date: 2026-08-11
Status: proposed
Source: continuation of the Candid → billcheck port. Phase 3 (Ballot Measures + RAG)
is done and running. This phase is a prerequisite for Phase B (onboarding/landing
visual reskin) and Phase C (Representatives/Races upgrade).

## Goal

Replace billcheck's `UserProfile` fields (`income_range`, `filing_status`,
`student_status`, `loan_status`) with Candid's onboarding field set
(`housing_status`, `commute_method`, `has_children`, `age_bracket`,
`household_income_bracket`), per the user's explicit choice to match Candid
field-for-field rather than keep billcheck's fields under a reskinned UI.
`zip_code`, `topic_interests`, and `about_me` are unchanged — they already match
Candid's `zip`/`primary_concerns`/`goals` concepts.

This phase is backend-plus-minimal-frontend-sync only: `ProfileForm.tsx` gets its
fields/steps updated so the app keeps building and working end-to-end, but keeps
its current plain-CSS presentation. The Candid-styled wizard (progress bar,
animations, Syne/Newsreader typography) is Phase B, on top of this.

## New field definitions

```python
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
```

These match Candid's `OnboardingForm.tsx` step values exactly (confirmed from source,
not the aspirational `CANDID.md`).

## Breaking change this creates, and why it's unavoidable

billcheck's `impact_estimator.py` currently reasons about provisions using
`filing_status`/`student_status`/`loan_status` (e.g. "a student-loan provision," "a
filing-status-specific rule"). Candid's field set has no equivalent to any of
these — dropping them means the impact estimator loses the ability to reason about
tax-filing-specific or student-loan-specific provisions. This is a real capability
regression versus billcheck's original design, made in service of the user's
explicit choice to match Candid's field set exactly rather than keep a superset.
Documenting it here so it's a known tradeoff, not a silent loss.

## Database migration — requires wiping existing profile data

billcheck has no Alembic; schema evolution is a manual additive-only allowlist in
`app/core/database.py` (`_ADDED_COLUMNS`, backfills new nullable columns onto an
existing SQLite table on startup). That mechanism only *adds* columns — it can't
remove the old `income_range`/`filing_status`/`student_status`/`loan_status`
columns' `NOT NULL` constraints from the already-created `userprofile` table.
Since those old columns stay `NOT NULL` at the SQLite level even after being
deleted from the `UserProfile` Python class, every new profile creation (via the
updated code) would fail with a `NOT NULL constraint failed` error — the mismatch
between the ORM class and the physical table's actual constraints would break
profile creation entirely, not just leave orphaned columns.

**This means any existing saved profile in your local `backend/legis.db` will be
lost** — the plan drops and recreates just the `userprofile` table (not `bill`,
not `ballotmeasure`, not any other table) as part of startup, guarded by a version
marker so it only runs once. This is a one-time dev-database change, not something
that touches production data (there is no deployed production database yet).

## Backend changes

**`app/schemas/user_profile.py`** — replace the four enums and the corresponding
`UserProfile`/`UserProfileWrite`/`UserProfileRead` fields as shown above. Add a
`SCHEMA_VERSION` marker table or a simple check the `database.py` migration step
uses to detect "old shape, needs rebuild" (see below).

**`app/core/database.py`** — add a one-time migration step, run before
`_backfill_added_columns()`: if the `userprofile` table exists and its columns
include the legacy `income_range` (a distinguishing marker of the old shape), drop
and let `create_all` recreate it fresh. Runs once; a fresh `create_all` on the new
shape afterward is a no-op on subsequent restarts.

**`app/services/impact_estimator.py`** — rewrite `_profile_to_prompt()` to format
`housing_status`, `commute_method`, `has_children`, `age_bracket`,
`household_income_bracket` instead of the old four fields. Rewrite `SYSTEM_PROMPT`
rule #1 to reference the new field types ("a renter/owner-specific provision, a
commute/transit provision, a childcare-related provision, an age-bracket program
like a senior or youth benefit, an income-threshold provision") instead of
"income threshold, filing-status-specific rule, student-loan provision." The
anti-hallucination guards (rules 3, 4, and the `_find_fabricated_dollar_amount`/
section-number verification in `estimate()`) are untouched — they don't reference
profile fields at all.

**`app/services/ballot_budget_predict.py`** — `INCOME_COEFFICIENTS` keys change
from billcheck's old 7-bucket scheme to Candid's 4-bucket scheme:
```python
INCOME_COEFFICIENTS = {
    "under_50k": 0.85,
    "50_100k": 1.0,
    "100_200k": 1.2,
    "over_200k": 1.45,
}
```
`RENTER_OWNER_COEFFICIENTS` is unchanged — it's already keyed by
`"renter"/"owner"/"other"`, which already matches `HousingStatus` exactly (no
change needed there, confirmed no coincidence — `VoterContext.housing_status` in
the Ballot Measures phase was already modeled after Candid's field).

**`app/api/ballot.py`** — `explain_measure()`'s call to `personalize_shift(...)`
currently passes `profile.income_range`; change to `profile.household_income_bracket`.

**Tests to update** (field values only, no new test cases needed — existing
coverage already exercises the same code paths):
- `tests/test_user_profiles_api.py` — `VALID_PROFILE` dict and all assertions
- `tests/test_impact_estimate_service.py` — the `UserProfile(...)` construction
- `tests/test_ballot_api.py` — the `UserProfile(...)` construction in
  `test_explain_returns_404_for_unknown_profile`

## Frontend changes (minimal sync, not visual reskin)

**`src/types/userProfile.ts`** — replace `IncomeRange`/`FilingStatus`/
`StudentStatus`/`LoanStatus` types and their `*_LABELS` records with
`HousingStatus`/`CommuteMethod`/`AgeBracket`/`HouseholdIncomeBracket` and matching
labels. Update `UserProfileWrite`/`UserProfile` interfaces.

**`src/components/ProfileForm.tsx`** — `STEPS` becomes `["about", "zip",
"housing", "commute", "children", "age", "income", "topics"]` (8 steps, mirroring
Candid's `OnboardingForm` step order exactly). `EMPTY_FORM` and the `load()`
effect's `setForm(...)` call get the new field names. The five old single-choice
step blocks (`income`/`filing`/`student`/`loans`) become five new ones
(`housing`/`commute`/`children`/`age`/`income`) using the same
`poll__question-block`/`poll__options`/`poll__option` classes and
`selectSingleChoice()` helper already in the file — no new UI patterns, just
different field/label sources. The `has_children` step is boolean, not an enum
list — two buttons ("Yes" / "No") calling `selectSingleChoice("has_children",
true/false)`. Review mode's `<dl>` rows get relabeled to match. This keeps the
existing plain-CSS `poll__*` visual structure exactly as it is today — Phase B
replaces that presentation layer, not this phase.

## Out of scope for this phase

Visual restyle of the wizard (Phase B). `NavHeader` port (Phase B). Landing page
(Phase B). Representatives/Races (Phase C). `HouseholdImpactPanel.tsx` needs no
changes — it only uses `profileId`, never the profile's specific fields.

## Testing

Existing backend test suite (79 tests as of the last phase) continues to be the
coverage bar — the three test files listed above get their fixture data updated
to the new field values; no test logic changes since the code paths under test
(create/read/update profile, impact estimate generation, ballot explain) are
unchanged, only the field names flowing through them.
