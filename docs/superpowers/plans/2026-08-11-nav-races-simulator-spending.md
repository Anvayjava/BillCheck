# NavHeader + Races + Simulate + Spending Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add "Races," "Simulate," and "Spending" tabs to billcheck's nav bar, backed by real ported Candid pages (`races/page.tsx`, `ImpactSimulator.tsx`, `BudgetVisualizer.tsx`), with the header restyled using Candid's real `NavHeader.tsx`.

**Architecture:** New backend legislator service (`civic_legislators.py`, ported from Candid's `civic.py`) backs a new `/api/races` endpoint, shared foundation for the Races page. A second new service (`follow_money.py`) backs `/api/follow-the-money` with Candid's real (fictional-candidate) data, ported verbatim per prior user direction. Frontend components are copied close to verbatim from Candid's real source files, adapted only for Vite/no-routing/real-profile mechanics.

**Tech Stack:** FastAPI, SQLModel, pytest (backend). React 19, `framer-motion`, `swr`, `recharts`, `lucide-react` (frontend — `recharts`/`lucide-react` already installed from the Ballot Measures phase).

## Global Constraints

- ZIP→state resolution goes through billcheck's real `district_lookup.get_district_for_zip` (Census-backed), not Candid's static `zip_coords.py` table — same convention as the Ballot Measures phase.
- Fabricated/templated data (`_budget_stance()`'s hash-jittered party template, `follow_money.py`'s fictional candidate names) is ported verbatim — confirmed acceptable by the user in an earlier session.
- No new frontend test framework — these components get `tsc -b` + manual browser verification, matching the Ballot Measures phase's convention.
- Candid's `NavHeader.tsx`'s "Change ZIP code" / "Start over" localStorage-clearing menu items are dropped — billcheck's profile is server-persisted, not localStorage; "Edit profile" (navigate to the profile tab) is the one action that maps cleanly.
- Source files referenced below live at `/private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/`.

---

## Task 1: Legislator data files + civic_legislators service

**Files:**
- Create: `backend/app/data/legislators-current.json` (copy)
- Create: `backend/app/data/legislators-social-media.json` (copy)
- Create: `backend/app/services/civic_legislators.py`
- Test: `backend/tests/test_civic_legislators.py`

**Interfaces:**
- Produces: `get_legislators_for_state(state, *, legislators=None, social_map=None, bio_fetcher=_fetch_wiki_bio) -> list[dict]`, `build_races_for_state(state, **same kwargs) -> list[dict]`, `_budget_stance(party, bioguide_id) -> dict[str, int]`, `_PARTY_STANCES: dict`

- [ ] **Step 1: Copy the two data files**

```bash
mkdir -p /Users/paurushjain/Documents/CAchallenge/backend/app/data
cp /private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/backend/data/legislators-current.json \
   /Users/paurushjain/Documents/CAchallenge/backend/app/data/legislators-current.json
cp /private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/backend/data/legislators-social-media.json \
   /Users/paurushjain/Documents/CAchallenge/backend/app/data/legislators-social-media.json
```

- [ ] **Step 2: Write the failing test**

```python
# backend/tests/test_civic_legislators.py
from app.services.civic_legislators import _budget_stance, build_races_for_state, get_legislators_for_state

FIXTURE_LEGISLATORS = [
    {
        "id": {"bioguide": "T000001"},
        "name": {"first": "Jane", "last": "Testsen"},
        "terms": [
            {
                "state": "CA",
                "party": "Democrat",
                "type": "sen",
                "url": "https://example.com/jane",
                "phone": "202-555-0100",
                "contact_form": "https://example.com/jane/contact",
            }
        ],
    },
    {
        "id": {"bioguide": "T000002"},
        "name": {"first": "Bob", "last": "Testman"},
        "terms": [{"state": "CA", "party": "Republican", "type": "rep", "district": 5, "url": "https://example.com/bob"}],
    },
    {
        "id": {"bioguide": "T000003"},
        "name": {"first": "Amy", "last": "Otherstate"},
        "terms": [{"state": "NY", "party": "Democrat", "type": "sen"}],
    },
]


def _no_bio(name: str) -> str:
    return ""


def test_filters_legislators_by_state():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    names = {leg["name"] for leg in result}
    assert names == {"Jane Testsen", "Bob Testman"}


def test_maps_party_democrat_to_democratic():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    jane = next(leg for leg in result if leg["name"] == "Jane Testsen")
    assert jane["party"] == "Democratic"


def test_senate_position_label():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    jane = next(leg for leg in result if leg["name"] == "Jane Testsen")
    assert jane["experience"] == ["U.S. Senator — CA"]


def test_house_position_label_includes_district():
    result = get_legislators_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    bob = next(leg for leg in result if leg["name"] == "Bob Testman")
    assert bob["experience"] == ["U.S. Representative — CA District 5"]


def test_budget_stance_is_deterministic():
    s1 = _budget_stance("Democratic", "T000001")
    s2 = _budget_stance("Democratic", "T000001")
    assert s1 == s2


def test_budget_stance_stays_within_variation_bounds():
    from app.services.civic_legislators import _PARTY_STANCES

    stance = _budget_stance("Democratic", "T000001")
    base = _PARTY_STANCES["Democratic"]
    for category, value in base.items():
        assert abs(stance[category] - value) <= 5


def test_budget_stance_varies_between_legislators_of_same_party():
    s1 = _budget_stance("Democratic", "T000001")
    s2 = _budget_stance("Democratic", "T000099")
    assert s1 != s2


def test_build_races_groups_senate_into_one_race_and_house_per_district():
    races = build_races_for_state("CA", legislators=FIXTURE_LEGISLATORS, social_map={}, bio_fetcher=_no_bio)
    race_ids = {r["race_id"] for r in races}
    assert race_ids == {"us-senate-ca", "us-house-ca-5"}
    senate_race = next(r for r in races if r["race_id"] == "us-senate-ca")
    assert len(senate_race["candidates"]) == 1
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_civic_legislators.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 4: Write the service**

Port from `backend/services/civic.py` (source path above), with these exact adaptations:
- Remove `from data.zip_coords import zip_to_state` import.
- Change `import requests` to `import httpx` — `httpx.get(url, headers=..., timeout=...)` is a drop-in replacement for the single `requests.get(...)` call in `_fetch_wiki_bio`; billcheck already depends on `httpx`, no need for a second HTTP client library.
- `DATA_DIR = Path(__file__).resolve().parent.parent / "data"` stays as-is — relative to `app/services/civic_legislators.py`, this correctly resolves to `app/data/` (Step 1's copy destination).
- Rename `get_legislators_for_zip(zip_code)` → `get_legislators_for_state(state, *, legislators=None, social_map=None, bio_fetcher=_fetch_wiki_bio)`. Remove the internal `state = zip_to_state(zip_code)` line — `state` is now a parameter. Add `legislators = _LEGISLATORS if legislators is None else legislators` and `social_map = _SOCIAL_MAP if social_map is None else social_map` at the top, then use those local names everywhere `_LEGISLATORS`/`_SOCIAL_MAP` were referenced in the loop. Replace the hardcoded `_fetch_wiki_bio(item["name"])` call in the `ThreadPoolExecutor` block with `bio_fetcher(item["name"])`.
- Rename `build_races_for_zip(zip_code)` → `build_races_for_state(state, *, legislators=None, social_map=None, bio_fetcher=_fetch_wiki_bio)`. Remove its internal `state = zip_to_state(zip_code)` line (state is now the parameter). Pass `legislators=legislators, social_map=social_map, bio_fetcher=bio_fetcher` through to its internal `get_legislators_for_state(state, ...)` call.
- Everything else — `_PARTY_STANCES`, `_PARTY_PRIORITIES`, `_bio_cache`/`_bio_lock`, `_fetch_wiki_bio`'s body (just swap `requests.get` for `httpx.get`, same kwargs), `_budget_stance`'s hash-jitter logic, the party-name mapping, photo URL construction, and the Senate/House grouping logic in `build_races_for_state` — copied verbatim.

Save as `backend/app/services/civic_legislators.py`.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_civic_legislators.py -v`
Expected: PASS (8 tests)

- [ ] **Step 6: Commit**

```bash
git add backend/app/data/legislators-current.json backend/app/data/legislators-social-media.json backend/app/services/civic_legislators.py backend/tests/test_civic_legislators.py
git commit -m "feat: port real legislator data service (civic_legislators)"
```

---

## Task 2: Races API router

**Files:**
- Create: `backend/app/schemas/race.py`
- Create: `backend/app/api/races.py`
- Test: `backend/tests/test_races_api.py`

**Interfaces:**
- Consumes: `build_races_for_state` (Task 1), `get_district_for_zip`/`ZipCentroidNotFoundError` from `app.services.district_lookup`
- Produces: `GET /api/races?zip=`, `GET /api/races/{race_id}?zip=`

- [ ] **Step 1: Write the schema**

```python
# backend/app/schemas/race.py
from pydantic import BaseModel


class Source(BaseModel):
    title: str
    url: str
    source_type: str
    accessed_date: str


class Candidate(BaseModel):
    name: str
    party: str
    bio: str
    photo_url: str = ""
    website: str = ""
    phone: str = ""
    email: str = ""
    social: dict[str, str] = {}
    top_priorities: list[str] = []
    budget_stance: dict[str, int] = {}
    platform_summary: str = ""
    experience: list[str] = []
    endorsements: list[str] = []
    sources: list[Source] = []


class Race(BaseModel):
    race_id: str
    position: str
    jurisdiction: str
    division_id: str = ""
    district: str = ""
    candidates: list[Candidate]
```

- [ ] **Step 2: Write the failing test**

```python
# backend/tests/test_races_api.py
def test_races_endpoint_returns_list_for_known_zip(client):
    response = client.get("/api/races?zip=90210")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_race_detail_returns_404_for_unknown_race_id(client):
    response = client.get("/api/races/does-not-exist?zip=90210")
    assert response.status_code == 404
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_races_api.py -v`
Expected: FAIL — 404 on the whole route (not registered yet)

- [ ] **Step 4: Write the router**

```python
# backend/app/api/races.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.race import Race
from app.services.civic_legislators import build_races_for_state
from app.services.district_lookup import ZipCentroidNotFoundError, get_district_for_zip

router = APIRouter(prefix="/api/races", tags=["races"])


async def _resolve_state(zip: str, session: Session, settings: Settings) -> str:
    try:
        district = await get_district_for_zip(zip, session, settings)
        return district.state_abbr
    except ZipCentroidNotFoundError:
        return "CA"


@router.get("", response_model=list[Race])
async def list_races(
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[Race]:
    state = await _resolve_state(zip, session, settings)
    try:
        return build_races_for_state(state)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not load race data: {exc}") from exc


@router.get("/{race_id}", response_model=Race)
async def get_race(
    race_id: str,
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Race:
    state = await _resolve_state(zip, session, settings)
    for race in build_races_for_state(state):
        if race["race_id"] == race_id:
            return race
    raise HTTPException(status_code=404, detail=f"Race {race_id!r} not found")
```

- [ ] **Step 5: Register the router in main.py**

Add the import alongside the other routers:

```python
from app.api.races import router as races_router
```

Add alongside the other `app.include_router(...)` calls:

```python
app.include_router(races_router)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `pytest tests/test_races_api.py -v`
Expected: PASS (2 tests)

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/race.py backend/app/api/races.py backend/app/main.py backend/tests/test_races_api.py
git commit -m "feat: add races API router"
```

---

## Task 3: Follow-the-Money API router

**Files:**
- Create: `backend/app/schemas/follow_money.py`
- Create: `backend/app/services/follow_money.py`
- Create: `backend/app/api/follow_money.py`
- Test: `backend/tests/test_follow_money.py`

**Interfaces:**
- Produces: `get_follow_money_for_state(state: str) -> FollowMoneyResponse`, `GET /api/follow-the-money?zip=`

- [ ] **Step 1: Write the schema**

```python
# backend/app/schemas/follow_money.py
from pydantic import BaseModel


class BudgetCategory(BaseModel):
    category: str
    label: str
    current_pct: float
    current_usd: int


class CandidateBudgetPlan(BaseModel):
    candidate_name: str
    shifts: dict[str, float]


class FollowMoneyResponse(BaseModel):
    jurisdiction: str
    total_budget_usd: int
    current_breakdown: list[BudgetCategory]
    candidate_plans: list[CandidateBudgetPlan]
```

- [ ] **Step 2: Write the failing test**

```python
# backend/tests/test_follow_money.py
from app.services.follow_money import get_follow_money_for_state


def test_returns_ca_budget_breakdown():
    result = get_follow_money_for_state("CA")
    assert result.jurisdiction == "California County"
    categories = {c.category for c in result.current_breakdown}
    assert categories == {"housing", "education", "transportation", "public_safety", "environment"}


def test_unknown_state_falls_back_to_ca_defaults():
    result = get_follow_money_for_state("ZZ")
    assert result.jurisdiction == "California County"


def test_follow_money_endpoint_returns_200(client):
    response = client.get("/api/follow-the-money?zip=90210")
    assert response.status_code == 200
    assert response.json()["jurisdiction"]
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_follow_money.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 4: Write the service**

Port `BUDGETS_BY_STATE` and `CANDIDATE_PLANS_BY_STATE` verbatim from `backend/routers/follow_money.py` (source path above — same dict literals, same fictional candidate names, per the user's explicit "port as-is" instruction):

```python
# backend/app/services/follow_money.py
from app.schemas.follow_money import BudgetCategory, CandidateBudgetPlan, FollowMoneyResponse

BUDGETS_BY_STATE = {
    "CA": {
        "jurisdiction": "California County",
        "total_budget_usd": 4_818_000_000,
        "categories": {
            "housing": {"label": "Housing & Community Development", "pct": 22.1, "usd": 1_065_000_000},
            "education": {"label": "Education & Libraries", "pct": 29.7, "usd": 1_430_000_000},
            "transportation": {"label": "Transportation & Infrastructure", "pct": 16.2, "usd": 780_000_000},
            "public_safety": {"label": "Public Safety & Justice", "pct": 23.0, "usd": 1_108_000_000},
            "environment": {"label": "Environment & Sustainability", "pct": 9.0, "usd": 435_000_000},
        },
    },
    "NY": {
        "jurisdiction": "New York County",
        "total_budget_usd": 7_200_000_000,
        "categories": {
            "housing": {"label": "Housing & Community Development", "pct": 18.5, "usd": 1_332_000_000},
            "education": {"label": "Education & Libraries", "pct": 32.0, "usd": 2_304_000_000},
            "transportation": {"label": "Transportation & Infrastructure", "pct": 20.0, "usd": 1_440_000_000},
            "public_safety": {"label": "Public Safety & Justice", "pct": 21.5, "usd": 1_548_000_000},
            "environment": {"label": "Environment & Sustainability", "pct": 8.0, "usd": 576_000_000},
        },
    },
    "TX": {
        "jurisdiction": "Texas County",
        "total_budget_usd": 3_100_000_000,
        "categories": {
            "housing": {"label": "Housing & Community Development", "pct": 12.0, "usd": 372_000_000},
            "education": {"label": "Education & Libraries", "pct": 28.0, "usd": 868_000_000},
            "transportation": {"label": "Transportation & Infrastructure", "pct": 25.0, "usd": 775_000_000},
            "public_safety": {"label": "Public Safety & Justice", "pct": 28.0, "usd": 868_000_000},
            "environment": {"label": "Environment & Sustainability", "pct": 7.0, "usd": 217_000_000},
        },
    },
    "PA": {
        "jurisdiction": "Pennsylvania County",
        "total_budget_usd": 2_200_000_000,
        "categories": {
            "housing": {"label": "Housing & Community Development", "pct": 15.0, "usd": 330_000_000},
            "education": {"label": "Education & Libraries", "pct": 31.0, "usd": 682_000_000},
            "transportation": {"label": "Transportation & Infrastructure", "pct": 19.0, "usd": 418_000_000},
            "public_safety": {"label": "Public Safety & Justice", "pct": 26.0, "usd": 572_000_000},
            "environment": {"label": "Environment & Sustainability", "pct": 9.0, "usd": 198_000_000},
        },
    },
}
DEFAULT_BUDGET = BUDGETS_BY_STATE["CA"]

CANDIDATE_PLANS_BY_STATE = {
    "CA": {
        "Maria Gonzalez": {"housing": 5.0, "education": 3.0, "transportation": 4.0, "public_safety": -1.0, "environment": 2.0},
        "James Chen": {"housing": -1.0, "education": 2.0, "transportation": 1.0, "public_safety": 5.0, "environment": -2.0},
        "Priya Patel": {"housing": 3.0, "education": 1.0, "transportation": 2.0, "public_safety": 0.0, "environment": 6.0},
    },
    "NY": {
        "Angela Reyes": {"housing": 6.0, "education": 2.0, "transportation": 3.0, "public_safety": -2.0, "environment": 1.0},
        "Marcus Dunlap": {"housing": -1.0, "education": 1.0, "transportation": 2.0, "public_safety": 6.0, "environment": -1.0},
    },
    "TX": {
        "Carlos Vega": {"housing": 2.0, "education": 5.0, "transportation": 2.0, "public_safety": 1.0, "environment": 3.0},
        "Dana Holloway": {"housing": -2.0, "education": 1.0, "transportation": 4.0, "public_safety": 5.0, "environment": -3.0},
    },
    "PA": {
        "Diane Kowalski": {"housing": 4.0, "education": 3.0, "transportation": 5.0, "public_safety": 0.0, "environment": 2.0},
        "Frank Russo": {"housing": -1.0, "education": 2.0, "transportation": 1.0, "public_safety": 5.0, "environment": -1.0},
    },
}
DEFAULT_PLANS = CANDIDATE_PLANS_BY_STATE["CA"]


def get_follow_money_for_state(state: str) -> FollowMoneyResponse:
    budget = BUDGETS_BY_STATE.get(state, DEFAULT_BUDGET)
    plans = CANDIDATE_PLANS_BY_STATE.get(state, DEFAULT_PLANS)

    breakdown = [
        BudgetCategory(category=cat, label=info["label"], current_pct=info["pct"], current_usd=info["usd"])
        for cat, info in budget["categories"].items()
    ]
    candidate_plans = [CandidateBudgetPlan(candidate_name=name, shifts=shifts) for name, shifts in plans.items()]

    return FollowMoneyResponse(
        jurisdiction=budget["jurisdiction"],
        total_budget_usd=budget["total_budget_usd"],
        current_breakdown=breakdown,
        candidate_plans=candidate_plans,
    )
```

- [ ] **Step 5: Write the router**

```python
# backend/app/api/follow_money.py
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.races import _resolve_state
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.schemas.follow_money import FollowMoneyResponse
from app.services.follow_money import get_follow_money_for_state

router = APIRouter(prefix="/api/follow-the-money", tags=["follow-the-money"])


@router.get("", response_model=FollowMoneyResponse)
async def follow_the_money(
    zip: str = Query(default="94601"),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> FollowMoneyResponse:
    state = await _resolve_state(zip, session, settings)
    return get_follow_money_for_state(state)
```

- [ ] **Step 6: Register the router in main.py**

Add the import alongside the other routers:

```python
from app.api.follow_money import router as follow_money_router
```

Add alongside the other `app.include_router(...)` calls:

```python
app.include_router(follow_money_router)
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `pytest tests/test_follow_money.py -v`
Expected: PASS (3 tests)

- [ ] **Step 8: Run the full backend test suite**

Run: `pytest -v`
Expected: all tests pass (Tasks 1-3 combined, plus every pre-existing test).

- [ ] **Step 9: Commit**

```bash
git add backend/app/schemas/follow_money.py backend/app/services/follow_money.py backend/app/api/follow_money.py backend/app/main.py backend/tests/test_follow_money.py
git commit -m "feat: port follow-the-money API router with real Candid budget data"
```

---

## Task 4: Frontend dependencies + shared types/data

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/src/lib/candidTypes.ts`
- Create: `frontend/src/lib/budgetByState.json` (copy)
- Create: `frontend/src/lib/budgetData.ts`

**Interfaces:**
- Produces: `CATEGORY_COLORS`, `CategoryType`, `FollowMoneyResponse`, `FollowMoneyBudgetCategory`, `FollowMoneyCandidatePlan` (candidTypes.ts); `getBudgetForState(stateAbbr: string) -> BudgetSlice[]` (budgetData.ts)

- [ ] **Step 1: Install new dependencies**

```bash
cd /Users/paurushjain/Documents/CAchallenge/frontend
npm install framer-motion swr
```

- [ ] **Step 2: Copy the real per-state budget data**

```bash
cp /private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/frontend/lib/budget-by-state.json \
   /Users/paurushjain/Documents/CAchallenge/frontend/src/lib/budgetByState.json
```

- [ ] **Step 3: Write candidTypes.ts**

Ported from Candid's `frontend/lib/types.ts` — only the pieces actually consumed by the components in this plan (`CATEGORY_COLORS`/`CategoryType` for the Races page's priority tags, `FollowMoneyResponse` and its nested types for the Spending page). The `UserProfile`/`Citation`/`BudgetShift`/`ExplainResponse` types in Candid's original file are dropped — billcheck already has its own equivalents from earlier phases.

```typescript
// frontend/src/lib/candidTypes.ts
export type CategoryType =
  | "housing"
  | "education"
  | "transportation"
  | "public_safety"
  | "environment"
  | "healthcare"
  | "economy"
  | "other";

// Paper & Pastels — muted enough to feel stationery-like, saturated enough for text legibility
export const CATEGORY_COLORS: Record<CategoryType, string> = {
  housing: "#7C6FD4",
  education: "#C2955A",
  transportation: "#5BA89F",
  public_safety: "#C9706C",
  environment: "#6AAB74",
  healthcare: "#5B9BC4",
  economy: "#B8944A",
  other: "#94a3b8",
};

export interface FollowMoneyBudgetCategory {
  category: string;
  label: string;
  current_pct: number;
  current_usd: number;
}

export interface FollowMoneyCandidatePlan {
  candidate_name: string;
  shifts: Record<string, number>;
}

export interface FollowMoneyResponse {
  jurisdiction: string;
  total_budget_usd: number;
  current_breakdown: FollowMoneyBudgetCategory[];
  candidate_plans: FollowMoneyCandidatePlan[];
}
```

- [ ] **Step 4: Write budgetData.ts**

Ported from Candid's `frontend/lib/budget-data.ts`, adjusted to import the renamed JSON file:

```typescript
// frontend/src/lib/budgetData.ts
import budgetByState from "./budgetByState.json";

const COLORS: Record<string, string> = {
  education: "#4F86C6",
  housing: "#E8875A",
  transportation: "#6BAE75",
  public_safety: "#C47DBB",
  environment: "#5BB8C4",
  healthcare: "#E8C15A",
};

const LABELS: Record<string, string> = {
  education: "Education",
  housing: "Housing",
  transportation: "Transportation",
  public_safety: "Public Safety",
  environment: "Environment",
  healthcare: "Healthcare",
};

export interface BudgetSlice {
  id: string;
  label: string;
  amount: number;
  pct_change: number;
  color: string;
}

type BudgetByState = Record<string, Record<string, { amount: number; pct_change: number }>>;

export function getBudgetForState(stateAbbr: string): BudgetSlice[] {
  const data = budgetByState as BudgetByState;
  const state = data[stateAbbr] ?? data["CA"];
  return Object.entries(state).map(([id, d]) => ({
    id,
    label: LABELS[id] ?? id,
    amount: d.amount,
    pct_change: d.pct_change,
    color: COLORS[id] ?? "#999",
  }));
}
```

- [ ] **Step 5: Verify JSON import + type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep -E "budgetData|candidTypes|budgetByState" || echo "no errors in new lib files"`
Expected: `no errors in new lib files`. If `tsc` reports it can't find a type declaration for the `.json` import, add `"resolveJsonModule": true` to `frontend/tsconfig.app.json`'s `compilerOptions` and re-run.

- [ ] **Step 6: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/lib/candidTypes.ts frontend/src/lib/budgetByState.json frontend/src/lib/budgetData.ts
git commit -m "feat: add framer-motion/swr deps and shared Candid types/budget data"
```

---

## Task 5: Frontend hooks (useCandidProfile, useCandidRaces, useFollowMoney)

**Files:**
- Create: `frontend/src/hooks/useCandidProfile.ts`
- Create: `frontend/src/hooks/useCandidRaces.ts`
- Create: `frontend/src/hooks/useFollowMoney.ts`

**Interfaces:**
- Consumes: `getStoredProfileId`, `fetchProfile` (`api/userProfile.ts`), `UserProfile` (`types/userProfile.ts`), `API_BASE_URL` (`api/http.ts`), `FollowMoneyResponse` (Task 4)
- Produces: `useCandidProfile() -> { profile: UserProfile | null }`, `useCandidRaces(profile) -> { races: Race[], isLoading, error }`, `useFollowMoney(zip) -> { data: FollowMoneyResponse | null, isLoading, error }`, plus exported `Race`/`RaceCandidate`/`RaceSource` types from `useCandidRaces.ts`

- [ ] **Step 1: Write useCandidProfile.ts**

Candid's `useUserProfile()` is a pure `localStorage` wrapper; billcheck's profile is server-persisted, so this fetches the real profile instead — same `{ profile }` shape every consumer below expects.

```typescript
// frontend/src/hooks/useCandidProfile.ts
import { useEffect, useState } from "react";
import { fetchProfile, getStoredProfileId } from "../api/userProfile";
import type { UserProfile } from "../types/userProfile";

export function useCandidProfile() {
  const [profile, setProfile] = useState<UserProfile | null>(null);

  useEffect(() => {
    const id = getStoredProfileId();
    if (!id) return;
    fetchProfile(id)
      .then(setProfile)
      .catch(() => setProfile(null));
  }, []);

  return { profile };
}
```

- [ ] **Step 2: Write useCandidRaces.ts**

Ported from Candid's `frontend/hooks/useRaces.ts` — same `Race`/`RaceCandidate`/`RaceSource` shapes (matching the backend `app/schemas/race.py` from Task 2 field-for-field), same SWR usage, only the import source and profile type change.

```typescript
// frontend/src/hooks/useCandidRaces.ts
import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { UserProfile } from "../types/userProfile";

export interface RaceSource {
  title: string;
  url: string;
  source_type: string;
  accessed_date: string;
}

export interface RaceCandidate {
  name: string;
  party: string;
  bio: string;
  photo_url: string;
  website: string;
  phone: string;
  email: string;
  social: Record<string, string>;
  top_priorities: string[];
  budget_stance: Record<string, number>;
  platform_summary: string;
  experience: string[];
  endorsements: string[];
  sources: RaceSource[];
}

export interface Race {
  race_id: string;
  position: string;
  jurisdiction: string;
  division_id?: string;
  district?: string;
  candidates: RaceCandidate[];
}

const fetcher = (url: string) =>
  fetch(url).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });

export function useCandidRaces(profile: UserProfile | null) {
  const url = profile ? `${API_BASE_URL}/api/races?zip=${profile.zip_code}` : null;
  const { data, error, isLoading } = useSWR<Race[]>(url, fetcher, { shouldRetryOnError: false });
  return { races: Array.isArray(data) ? data : [], isLoading, error };
}
```

- [ ] **Step 3: Write useFollowMoney.ts**

Ported from Candid's `frontend/hooks/useFollowMoney.ts`, pointed at `candidTypes.ts`'s `FollowMoneyResponse` (Task 4).

```typescript
// frontend/src/hooks/useFollowMoney.ts
import useSWR from "swr";
import { API_BASE_URL } from "../api/http";
import type { FollowMoneyResponse } from "../lib/candidTypes";

const fetcher = (url: string) =>
  fetch(url).then((r) => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  });

export function useFollowMoney(zip: string | null) {
  const { data, error, isLoading } = useSWR<FollowMoneyResponse>(
    zip ? `${API_BASE_URL}/api/follow-the-money?zip=${zip}` : null,
    fetcher,
    { shouldRetryOnError: false },
  );
  return { data: data ?? null, isLoading, error };
}
```

- [ ] **Step 4: Verify type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep -E "useCandid|useFollowMoney" || echo "no errors in new hooks"`
Expected: `no errors in new hooks`

- [ ] **Step 5: Commit**

```bash
git add frontend/src/hooks/useCandidProfile.ts frontend/src/hooks/useCandidRaces.ts frontend/src/hooks/useFollowMoney.ts
git commit -m "feat: add Candid-ported data hooks (profile, races, follow-money)"
```

---

## Task 6: NavHeader (tab-state adapted)

**Files:**
- Create: `frontend/src/components/NavHeader.tsx`

**Interfaces:**
- Consumes: nothing from earlier tasks (self-contained)
- Produces: `CandidTab` type, `NavHeader` component with props `{ activeTab: CandidTab; onNavigate: (tab: CandidTab) => void; zipCode: string | null; onChangeProfile: () => void }`

- [ ] **Step 1: Write the component**

Adapted from Candid's `frontend/components/NavHeader.tsx` — same Tailwind classes and structure (fixed header, desktop nav, ZIP badge dropdown, mobile hamburger), with `Link`/`useRouter`/`usePathname` replaced by `onNavigate`/`activeTab` props, and the "Change ZIP code"/"Start over" menu items (which cleared `localStorage`) dropped per this plan's Global Constraints — "Edit profile" is the one action that maps onto billcheck's server-persisted profile.

```tsx
// frontend/src/components/NavHeader.tsx
import { useEffect, useRef, useState } from "react";

export type CandidTab =
  | "landing"
  | "profile"
  | "ballot"
  | "maps"
  | "simulate"
  | "races"
  | "spending"
  | "representatives";

interface NavHeaderProps {
  activeTab: CandidTab;
  onNavigate: (tab: CandidTab) => void;
  zipCode: string | null;
  onChangeProfile: () => void;
}

export function NavHeader({ activeTab, onNavigate, zipCode, onChangeProfile }: NavHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    if (menuOpen) document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [menuOpen]);

  useEffect(() => {
    setMobileOpen(false);
  }, [activeTab]);

  const hasProfile = !!zipCode;

  const navLinks: { tab: CandidTab; label: string }[] = [
    { tab: "landing", label: "Home" },
    { tab: hasProfile ? "ballot" : "profile", label: "Ballot" },
    { tab: "maps", label: "Map" },
    { tab: "simulate", label: "Simulate" },
    { tab: "races", label: "Races" },
    { tab: "spending", label: "Spending" },
  ];

  return (
    <header className="fixed top-0 inset-x-0 z-50 bg-white/90 backdrop-blur-md border-b border-zinc-200">
      <div className="max-w-6xl mx-auto flex items-center justify-between h-12 px-4 md:px-6">
        <button
          type="button"
          onClick={() => onNavigate("landing")}
          className="text-base font-black tracking-tight text-zinc-900 hover:text-zinc-600 transition-colors flex-shrink-0"
        >
          billcheck<span className="text-blue-500">.</span>
        </button>

        <nav className="hidden md:flex items-center gap-1">
          {navLinks.map((link) => {
            const isActive =
              link.label === "Ballot" ? activeTab === "ballot" || activeTab === "profile" : activeTab === link.tab;
            return (
              <button
                key={link.label}
                type="button"
                onClick={() => onNavigate(link.tab)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive ? "bg-zinc-100 text-zinc-900" : "text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50"
                }`}
              >
                {link.label}
              </button>
            );
          })}
        </nav>

        <div className="hidden md:flex items-center gap-2">
          {hasProfile && (
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setMenuOpen(!menuOpen)}
                className="flex items-center gap-2 pl-3 pr-2 py-1 rounded-full border border-zinc-200 hover:border-zinc-400 bg-white text-sm transition-colors"
              >
                <svg className="w-3.5 h-3.5 text-zinc-400" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                </svg>
                <span className="text-zinc-700 font-medium">{zipCode}</span>
                <svg
                  className={`w-3 h-3 text-zinc-400 transition-transform ${menuOpen ? "rotate-180" : ""}`}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {menuOpen && (
                <div className="absolute right-0 top-10 w-52 bg-white rounded-xl border border-zinc-200 shadow-xl py-1.5 z-50">
                  <button
                    type="button"
                    onClick={() => {
                      setMenuOpen(false);
                      onChangeProfile();
                    }}
                    className="w-full flex items-center gap-2.5 px-4 py-2.5 text-sm text-zinc-700 hover:bg-zinc-50 transition-colors text-left"
                  >
                    Edit profile
                  </button>
                </div>
              )}
            </div>
          )}

          {!hasProfile && (
            <button
              type="button"
              onClick={() => onNavigate("profile")}
              className="px-4 py-1.5 rounded-full text-sm font-semibold bg-zinc-900 text-white hover:bg-zinc-800 transition-colors"
            >
              Get started
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen(!mobileOpen)}
          className="md:hidden w-8 h-8 flex items-center justify-center rounded-lg hover:bg-zinc-100 transition-colors"
          aria-label="Menu"
        >
          {mobileOpen ? (
            <svg className="w-5 h-5 text-zinc-700" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          ) : (
            <svg className="w-5 h-5 text-zinc-700" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          )}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-zinc-100 bg-white px-4 pb-4 pt-2">
          <nav className="flex flex-col gap-1">
            {navLinks.map((link) => {
              const isActive =
                link.label === "Ballot" ? activeTab === "ballot" || activeTab === "profile" : activeTab === link.tab;
              return (
                <button
                  key={link.label}
                  type="button"
                  onClick={() => onNavigate(link.tab)}
                  className={`px-3 py-2.5 rounded-lg text-sm font-medium transition-colors text-left ${
                    isActive ? "bg-zinc-100 text-zinc-900" : "text-zinc-600 hover:bg-zinc-50"
                  }`}
                >
                  {link.label}
                </button>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
}
```

- [ ] **Step 2: Verify type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep NavHeader || echo "no errors in NavHeader.tsx"`
Expected: `no errors in NavHeader.tsx`

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/NavHeader.tsx
git commit -m "feat: port NavHeader adapted for tab-state instead of routing"
```

---

## Task 7: BudgetVisualizer (Spending page)

**Files:**
- Create: `frontend/src/components/BudgetVisualizer.tsx`

**Interfaces:**
- Consumes: `getBudgetForState` (Task 4), `useCandidProfile` (Task 5)
- Produces: default-exported `BudgetVisualizer` component (no props — matches Candid's, which reads the profile internally)

- [ ] **Step 1: Copy and adapt**

Copy `frontend/components/BudgetVisualizer.tsx` (source path above) to `frontend/src/components/BudgetVisualizer.tsx` verbatim — including the hardcoded `CANDIDATES` (Pat Gallagher/Ed Nutter) and `RIPPLE` narrative text, per this plan's Global Constraints — with these import changes only:

```typescript
// Replace:
import { CATEGORY_COLORS } from '@/lib/types';
import { getBudgetForState } from '@/lib/budget-data';
import { useUserProfile } from '@/hooks/useUserProfile';
import { zipToStateAbbr } from '@/lib/utils';

// With:
import { getBudgetForState } from "../lib/budgetData";
import { useCandidProfile } from "../hooks/useCandidProfile";
```

Note: `CATEGORY_COLORS` and `zipToStateAbbr` are imported in the original but never actually used in `BudgetVisualizer.tsx`'s body (verify this when copying — if either import is genuinely unused, drop it entirely rather than porting it, since `noUnusedLocals` is enabled in `tsconfig.app.json` and will fail the build on an unused import). The component derives its state abbreviation manually via `profile?.zip_code ? zipToStateAbbr(profile.zip_code) : 'CA'` — replace `zipToStateAbbr` with a minimal inline ZIP→state-abbreviation stand-in, since porting Candid's full `lib/utils.ts` zip3-to-state table is out of scope for this component. Add this small helper at the top of the file instead:

```typescript
// Minimal CA-focused stand-in for Candid's full zipToStateAbbr table — this
// component only needs *a* state abbreviation to pick which of the 4
// hardcoded states in budgetByState.json to show; billcheck's real ZIP→state
// resolution (Census-backed) isn't wired to this component, matching how
// Candid's own version used a static zip3 table rather than an API call.
function zipToStateAbbr(zip: string): string {
  const z3 = zip.replace(/\D/g, "").padStart(5, "0").slice(0, 3);
  if (z3 >= "900" && z3 <= "961") return "CA";
  if (z3 >= "100" && z3 <= "149") return "NY";
  if (z3 >= "750" && z3 <= "799") return "TX";
  if (z3 >= "150" && z3 <= "196") return "PA";
  return "CA";
}
```

Also replace the component's own `useUserProfile()` call with `useCandidProfile()` (same `{ profile }` return shape).

Change the `export default function BudgetVisualizer()` to a named export `export function BudgetVisualizer()` to match this codebase's convention (every other component in `src/components/` uses named exports, confirmed in `BallotMeasuresPage.tsx`/`BallotMeasureDetail.tsx`).

- [ ] **Step 2: Verify type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep BudgetVisualizer || echo "no errors in BudgetVisualizer.tsx"`
Expected: `no errors in BudgetVisualizer.tsx`

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/BudgetVisualizer.tsx
git commit -m "feat: port BudgetVisualizer (Spending page)"
```

---

## Task 8: RacesPage

**Files:**
- Create: `frontend/src/components/RacesPage.tsx`

**Interfaces:**
- Consumes: `useCandidProfile` (Task 5), `useCandidRaces`, `Race`, `RaceCandidate` (Task 5), `CATEGORY_COLORS` (Task 4)
- Produces: named-exported `RacesPage` component with prop `{ onNeedProfile: () => void }`

- [ ] **Step 1: Copy and adapt**

Copy `frontend/app/races/page.tsx` (source path above) to `frontend/src/components/RacesPage.tsx` verbatim — all the sub-components (`StanceDonut`, `ComparisonChart`, `VerifiedBadge`, `ProvenanceBadge`, `Avatar`, `PriorityTag`, `ContactBar`, `CandidateCard`, `RaceSection`, `SkeletonSection`) stay in the single file, matching Candid's structure — with these changes:

- Change the import block from:
```typescript
'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronDown, Globe, CheckCircle, Quote, Leaf, HeartPulse, BookOpen, TrendingUp, DollarSign, Home, ShieldCheck, Bus, Droplets, Zap } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, PieChart, Pie, Cell } from 'recharts';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useRaces, Race, RaceCandidate } from '@/hooks/useRaces';
import { CATEGORY_COLORS } from '@/lib/types';
```
to:
```typescript
import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown, Globe, CheckCircle, Quote, Leaf, HeartPulse, BookOpen, TrendingUp, DollarSign, Home, ShieldCheck, Bus, Droplets, Zap } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, PieChart, Pie, Cell } from "recharts";
import { useCandidProfile } from "../hooks/useCandidProfile";
import { useCandidRaces } from "../hooks/useCandidRaces";
import type { Race, RaceCandidate } from "../hooks/useCandidRaces";
import { CATEGORY_COLORS } from "../lib/candidTypes";
```
(drop `'use client'` — Vite has no server/client component distinction; drop `useRouter` — no client routing).

- Replace the default-exported `RacesPage()` function's signature and body. Original:
```tsx
export default function RacesPage() {
  const router = useRouter();
  const { profile } = useUserProfile();
  const { races, isLoading, error } = useRaces(profile);

  useEffect(() => {
    if (typeof window !== 'undefined' && !localStorage.getItem('candid_user_profile')) {
      router.replace('/');
    }
  }, [router]);
```
Becomes:
```tsx
interface RacesPageProps {
  onNeedProfile: () => void;
}

export function RacesPage({ onNeedProfile }: RacesPageProps) {
  const { profile } = useCandidProfile();
  const { races, isLoading, error } = useCandidRaces(profile);

  useEffect(() => {
    if (!profile) {
      onNeedProfile();
    }
  }, [profile, onNeedProfile]);
```
(same idea as Candid's redirect-if-no-profile guard, but calling a passed-in callback instead of a Next.js router — `App.tsx` in Task 9 wires this to switch tabs).

Everything else in the file — the `PARTY_COLORS`, `JURISDICTION_LABELS`, `KNOWN_PRIORITIES`, `PARTY_FALLBACK`, `getTopPriorities`, `priorityCategory`, `PRIORITY_ICONS`, every sub-component's JSX/styling, and the rest of the page body (skeleton loading, error state, jurisdiction grouping/sorting) — copied verbatim, no changes.

- [ ] **Step 2: Verify type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep RacesPage || echo "no errors in RacesPage.tsx"`
Expected: `no errors in RacesPage.tsx`

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/RacesPage.tsx
git commit -m "feat: port RacesPage with candidate comparison cards"
```

---

## Task 9: ImpactSimulator

**Files:**
- Create: `frontend/src/components/ImpactSimulator.tsx`
- Modify: `frontend/src/ballot.css` (font variable definitions)

**Interfaces:**
- Consumes: `useCandidProfile` (Task 5), `API_BASE_URL` (`api/http.ts`)
- Produces: named-exported `ImpactSimulator` component (no props)

- [ ] **Step 1: Add the Syne/Newsreader CSS custom properties**

Candid's `ImpactSimulator.tsx` loads Syne/Newsreader via `next/font/google` and references them as `var(--font-syne)`/`var(--font-newsreader)`. Those two fonts are already loaded via `<link>` in `index.html` (added during the Ballot Measures phase) but the CSS variables themselves were only defined inside `.ballot-scope`. Add them at `:root` scope in `frontend/src/ballot.css` so `ImpactSimulator.tsx` (mounted outside `.ballot-scope`) can use them too:

```css
/* frontend/src/ballot.css — add near the top, before .ballot-scope */
:root {
  --font-syne: "Syne", sans-serif;
  --font-newsreader: "Newsreader", Georgia, serif;
}
```

- [ ] **Step 2: Copy and adapt**

Copy `frontend/components/ImpactSimulator.tsx` (source path above) to `frontend/src/components/ImpactSimulator.tsx` verbatim — the `CATS`, `BASE`, `PARTY_COLORS`, `MSGS` (all the persona/category narrative copy), `injectStyles()`, `redistribute()`, and the entire JSX body — with these changes:

- Change the import block from:
```typescript
'use client';
import { useState, useCallback, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Syne } from 'next/font/google';
import { Newsreader } from 'next/font/google';
import { useUserProfile } from '@/hooks/useUserProfile';

const syne       = Syne({ subsets: ['latin'], weight: ['800'], variable: '--font-syne' });
const newsreader = Newsreader({ subsets: ['latin'], weight: ['400'], style: ['italic'], variable: '--font-newsreader' });
```
to:
```typescript
import { useState, useCallback, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useCandidProfile } from "../hooks/useCandidProfile";
import { API_BASE_URL } from "../api/http";
```
(the `next/font/google` loader and its two `syne`/`newsreader` font-object variables are removed entirely — Step 1 already made the CSS variables they'd have produced available globally).

- In the component body, remove the className interpolation that referenced the font objects. Original:
```tsx
export default function ImpactSimulator() {
  const { profile } = useUserProfile();
  ...
  return (
    <div className={`${syne.variable} ${newsreader.variable} relative`} style={{ background: '#F9F7F2', minHeight: '100vh' }}>
```
Becomes:
```tsx
export function ImpactSimulator() {
  const { profile } = useCandidProfile();
  ...
  return (
    <div className="relative" style={{ background: "#F9F7F2", minHeight: "100vh" }}>
```

- Replace the hardcoded API base URL fetch. Original:
```typescript
  useEffect(() => {
    const base = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';
    fetch(`${base}/api/races`)
```
Becomes:
```typescript
  useEffect(() => {
    fetch(`${API_BASE_URL}/api/races`)
```

- The `persona` derivation (`profile?.housing_status === 'owner' ? 'owner' : profile?.housing_status === 'other' ? 'student' : 'renter'`) and `userState` line are unchanged — `profile.housing_status` already matches billcheck's real field (Phase A).

Everything else — all 5 category slider cards, the candidate selector, the live impact transcript feed, the allocation breakdown bar, every inline style object, and all the `MSGS` narrative text — copied verbatim.

- [ ] **Step 3: Verify type-check**

Run: `cd frontend && npx tsc -b 2>&1 | grep ImpactSimulator || echo "no errors in ImpactSimulator.tsx"`
Expected: `no errors in ImpactSimulator.tsx`

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/ImpactSimulator.tsx frontend/src/ballot.css
git commit -m "feat: port ImpactSimulator budget-slider game"
```

---

## Task 10: App.tsx wiring — new tabs + NavHeader integration

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.css`

**Interfaces:**
- Consumes: `NavHeader`, `CandidTab` (Task 6), `BudgetVisualizer` (Task 7), `RacesPage` (Task 8), `ImpactSimulator` (Task 9), `getStoredProfileId` (existing `api/userProfile.ts`)

- [ ] **Step 1: Read the current App.tsx before editing**

Run: `cat /Users/paurushjain/Documents/CAchallenge/frontend/src/App.tsx` — confirm the current `Tab` type, `NAV_ITEMS`, and header JSX (it was last touched in the Ballot Measures phase; this task's diffs below assume that state).

- [ ] **Step 2: Extend the Tab type and add lazy imports**

Add alongside the existing lazy imports (`MapsPage`, `BallotMeasuresPage`, `BallotMeasureDetail`):

```typescript
const BudgetVisualizer = lazy(() =>
  import("./components/BudgetVisualizer").then((m) => ({ default: m.BudgetVisualizer })),
);
const RacesPage = lazy(() => import("./components/RacesPage").then((m) => ({ default: m.RacesPage })));
const ImpactSimulator = lazy(() =>
  import("./components/ImpactSimulator").then((m) => ({ default: m.ImpactSimulator })),
);
import { NavHeader, type CandidTab } from "./components/NavHeader";
import { getStoredProfileId } from "./api/userProfile";
```

Change the `Tab` type to include the three new values and reuse `CandidTab` as its source of truth (avoids two parallel tab-name unions drifting apart):

```typescript
type Tab = CandidTab;
```

Update `NAV_ITEMS` — since `NavHeader` now renders its own nav links internally (Task 6), the old `NAV_ITEMS`-driven `<nav>` markup in the header JSX is being replaced wholesale in Step 4 below; `NAV_ITEMS` itself can be deleted.

- [ ] **Step 3: Add a zip-code lookup for NavHeader's profile badge**

`NavHeader` needs a `zipCode: string | null` prop. Rather than re-fetching the full profile again in `App.tsx`, add a lightweight state that's set once on mount by checking whether a profile id exists (the actual ZIP display is a nice-to-have, not critical path — `getStoredProfileId()` returning non-null is enough to know "has profile" for the header's conditional rendering, and `null` is an acceptable placeholder for the badge display until a page that already fetches the full profile is visited):

```typescript
const [hasStoredProfile] = useState<boolean>(() => getStoredProfileId() !== null);
```

- [ ] **Step 4: Replace the header JSX with NavHeader**

Replace the entire `<header className="site-header">...</header>` block with:

```tsx
<NavHeader
  activeTab={tab}
  onNavigate={setTab}
  zipCode={hasStoredProfile ? "•••••" : null}
  onChangeProfile={() => setTab("profile")}
/>
```

(The literal `"•••••"` placeholder is intentional and matches this task's scope — Task 3's global constraint note already flags that a full ZIP display would require fetching the profile in `App.tsx` itself, which is out of scope for this wiring task. `hasStoredProfile` still correctly drives whether the header shows the ZIP badge vs. "Get started".)

- [ ] **Step 5: Add the three new tab render branches**

Add alongside the existing `{tab === "ballot" && (...)}` branch:

```tsx
{tab === "spending" && (
  <Suspense fallback={<div className="bill-browser__panel">Loading spending data…</div>}>
    <BudgetVisualizer />
  </Suspense>
)}
{tab === "races" && (
  <Suspense fallback={<div className="bill-browser__panel">Loading races…</div>}>
    <RacesPage onNeedProfile={() => setTab("profile")} />
  </Suspense>
)}
{tab === "simulate" && (
  <Suspense fallback={<div className="bill-browser__panel">Loading simulator…</div>}>
    <ImpactSimulator />
  </Suspense>
)}
```

- [ ] **Step 6: Add top padding to clear the fixed NavHeader**

`NavHeader` is `fixed top-0` (h-12 = 48px tall), unlike the old in-flow `.site-header`. In `frontend/src/App.css`, find the `.app` class and add top padding:

```css
.app {
  position: relative;
  max-width: 1440px;
  margin: 0 auto;
  padding: 3.5rem 2.5rem 4rem;
}
```

(only the `padding` value's first number changes, from `0` to `3.5rem` — the horizontal/bottom padding stay the same as whatever the file currently has).

- [ ] **Step 7: Run type-check and build**

Run: `cd frontend && npm run build`
Expected: builds successfully with no TypeScript errors.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/App.tsx frontend/src/App.css
git commit -m "feat: wire NavHeader and add Races/Simulate/Spending tabs"
```

---

## Task 11: Full verification and restart servers

**Files:** none (verification only)

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && source venv/bin/activate && pytest -v`
Expected: all tests pass, including the new `test_civic_legislators.py`, `test_races_api.py`, `test_follow_money.py`.

- [ ] **Step 2: Restart the backend**

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN 2>/dev/null   # find and kill the stale PID(s)
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000
```

- [ ] **Step 3: Verify the new endpoints respond**

```bash
curl -s "http://localhost:8000/api/races?zip=94601" | head -c 300
curl -s "http://localhost:8000/api/follow-the-money?zip=94601" | head -c 300
```

Expected: JSON responses (a list of races with real CA legislator names/photos; a follow-the-money object with `jurisdiction: "California County"`).

- [ ] **Step 4: Restart the frontend (if not already running)**

```bash
cd frontend && npm run dev
```

- [ ] **Step 5: Manual check in browser**

Open the printed localhost URL. Confirm: the nav bar shows the new fixed-header style with Simulate/Races/Spending links; clicking "Spending" shows the budget donut with Pat Gallagher/Ed Nutter toggle; clicking "Simulate" shows the 5-category slider game with real candidates loaded from `/api/races`; clicking "Races" shows candidate cards with real photos/party/bio (or the "set up your profile" redirect to the profile tab if no profile exists yet).

No commit for this task — verification only. Report the localhost link back to the user.

---

## Self-Review Notes

- **Spec coverage:** Legislator data service + tests (Task 1), Races router (Task 2), Follow-the-Money router (Task 3), shared frontend types/data (Task 4), hooks (Task 5), NavHeader (Task 6), BudgetVisualizer (Task 7), RacesPage (Task 8), ImpactSimulator (Task 9), App.tsx wiring (Task 10), verification (Task 11) — every section of the design spec has a corresponding task.
- **Type consistency checked:** `Race`/`RaceCandidate` fields in `useCandidRaces.ts` (Task 5) match `app/schemas/race.py`'s `Race`/`Candidate` (Task 2) field-for-field. `FollowMoneyResponse` in `candidTypes.ts` (Task 4) matches `app/schemas/follow_money.py` (Task 3) field-for-field. `CandidTab` (Task 6) is reused directly as `App.tsx`'s `Tab` type (Task 10) rather than defining a second parallel union.
- **Known simplification, flagged not hidden:** Task 10's NavHeader integration uses a placeholder `"•••••"` for the ZIP badge rather than fetching the real ZIP, to keep that task's scope to wiring only. A follow-up could thread the already-fetched profile down from a page that has it, or give `App.tsx` its own `useCandidProfile()` call.
- **Deferred per the design spec:** Representatives page upgrade to share `civic_legislators.py` — not in this plan's scope, flagged as a natural follow-on once this phase ships.
