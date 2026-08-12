# Ballot Measures + RAG Explain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a "Ballot Measures" tab to billcheck: a list of state/federal legislation for the user's ZIP, each with a Groq-generated personalized plain-English explanation, grounded citations, and a predicted household budget impact — ported from the Candid hackathon project.

**Architecture:** New FastAPI router (`app/api/ballot.py`) backed by three new services (Pinecone semantic retrieval, Groq rerank, Groq generate) plus a ported sklearn budget regressor, with SQLite (not Pinecone) as the system of record for listing/filtering measures. New frontend tab following billcheck's existing `api/*.ts` + `types/*.ts` + component pattern, with Tailwind and 5 shadcn/ui primitives added as a one-time foundation since Candid's components depend on them and billcheck currently has neither.

**Tech Stack:** FastAPI, SQLModel/SQLite, Pinecone (`pinecone-client`), `sentence-transformers` (`all-MiniLM-L6-v2`, local/free), Groq via existing `AsyncOpenAI` pattern, scikit-learn (unpickling only), React 19 + Vite, Tailwind CSS, Radix UI primitives, Recharts.

## Global Constraints

- Reuse billcheck's existing Groq access pattern (`AsyncOpenAI` client pointed at `groq_api_base_url`, from `app/services/impact_estimator.py`) — do not add the separate `groq` PyPI package.
- Reuse billcheck's existing ZIP→state resolution (`app/services/district_lookup.get_district_for_zip`) — do not port Candid's `data/zip_coords.py`.
- SQLite is the system of record for measure listing/filtering (`BallotMeasure` table); Pinecone is used only for semantic chunk retrieval inside `/explain`. This deviates from Candid's literal code (which calls a ChromaDB-only `.get(where=...)` method on a Pinecone `Index` object — that call does not exist on Pinecone's client and always throws, so the original silently only ever returns hardcoded sample data). See the design spec's "One required deviation" section for the full rationale.
- Pydantic response models and Groq prompts (rerank + generate) are ported verbatim from Candid, field-for-field, prompt-for-prompt.
- `PINECONE_API_KEY` and `PINECONE_HOST` are already set in `backend/.env`. `OPENSTATES_API_KEY` is already set. `GROQ_API_KEY` is already set.
- No new frontend test framework — billcheck's frontend currently has none; follow that convention for new components. Backend services get pytest coverage, matching `backend/tests/`.

---

## Task 1: Backend dependencies, Pinecone settings, and budget model file

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/app/core/config.py`
- Create: `backend/app/ml_models/__init__.py` (empty)
- Create: `backend/app/ml_models/budget_regressor.pkl` (binary copy from Candid)

**Interfaces:**
- Produces: `Settings.pinecone_api_key: str | None`, `Settings.pinecone_host: str | None`, `Settings.pinecone_embedding_model: str = "all-MiniLM-L6-v2"`

- [ ] **Step 1: Add new dependencies to requirements.txt**

Append to `backend/requirements.txt`:

```
pinecone-client==5.0.1
sentence-transformers==3.3.1
scikit-learn==1.6.0
```

- [ ] **Step 2: Install and verify**

Run: `cd backend && source venv/bin/activate && pip install -r requirements.txt`
Expected: installs without error (sentence-transformers pulls in torch — this will take a few minutes on first install).

- [ ] **Step 3: Add Pinecone settings**

In `backend/app/core/config.py`, add inside the `Settings` class, after `groq_model`:

```python
    # Pinecone — vector DB for ballot-measure RAG explain pipeline
    pinecone_api_key: str | None = None
    pinecone_host: str | None = None
    pinecone_embedding_model: str = "all-MiniLM-L6-v2"
```

- [ ] **Step 4: Copy the trained budget regressor**

```bash
mkdir -p /Users/paurushjain/Documents/CAchallenge/backend/app/ml_models
touch /Users/paurushjain/Documents/CAchallenge/backend/app/ml_models/__init__.py
cp /private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/backend/models/budget_regressor.pkl \
   /Users/paurushjain/Documents/CAchallenge/backend/app/ml_models/budget_regressor.pkl
```

- [ ] **Step 5: Verify settings load**

Run: `cd backend && source venv/bin/activate && python -c "from app.core.config import get_settings; s = get_settings(); print(bool(s.pinecone_api_key), bool(s.pinecone_host))"`
Expected: `True True`

- [ ] **Step 6: Commit**

```bash
git add backend/requirements.txt backend/app/core/config.py backend/app/ml_models/
git commit -m "feat: add Pinecone/sklearn deps and ballot budget regressor model"
```

---

## Task 2: Ballot measure schemas + SQLite table

**Files:**
- Create: `backend/app/schemas/ballot_measure.py`
- Test: `backend/tests/test_ballot_measure_schema.py`

**Interfaces:**
- Produces: `Topic(BaseModel)`, `TOPICS: list[Topic]`, `Measure(BaseModel)`, `CATEGORY_IMPACT: dict[str, float]`, `BallotMeasure(SQLModel, table=True)` with fields `id, title, summary, full_text, category, state, jurisdiction, source_url, ingested_at`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ballot_measure_schema.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_measure_schema.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.schemas.ballot_measure'`

- [ ] **Step 3: Write the schema module**

```python
# backend/app/schemas/ballot_measure.py
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlmodel import Field, SQLModel


class Topic(BaseModel):
    id: str
    label: str
    icon: str


TOPICS: list[Topic] = [
    Topic(id="healthcare", label="Healthcare", icon="heart"),
    Topic(id="education", label="Education", icon="book"),
    Topic(id="housing", label="Housing & Rent", icon="home"),
    Topic(id="transportation", label="Transportation", icon="car"),
    Topic(id="environment", label="Environment & Energy", icon="leaf"),
    Topic(id="public_safety", label="Public Safety", icon="shield"),
    Topic(id="economy", label="Jobs & Economy", icon="briefcase"),
]

CATEGORY_IMPACT: dict[str, float] = {
    "healthcare": -120.0,
    "education": -85.0,
    "housing": -200.0,
    "transportation": -60.0,
    "environment": -45.0,
    "public_safety": -70.0,
    "economy": 150.0,
    "other": 0.0,
}


class Measure(BaseModel):
    measure_id: str
    title: str
    summary: str
    category: str
    personal_annual_usd: float


class BallotMeasure(SQLModel, table=True):
    """System of record for ballot measures ingested from OpenStates —
    used for listing/filtering. Full text lives here too (needed by
    /explain); embeddings of its chunks live in Pinecone under the same
    id, for semantic retrieval."""

    id: str = Field(primary_key=True)  # e.g. "ca-ab-1234-2025"
    title: str
    summary: str
    full_text: str
    category: str
    state: str = Field(index=True)
    jurisdiction: str = Field(default="state")  # "state" | "federal"
    source_url: str = ""
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_measure_schema.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/schemas/ballot_measure.py backend/tests/test_ballot_measure_schema.py
git commit -m "feat: add ballot measure schemas and SQLite table"
```

---

## Task 3: Explain-pipeline schemas

**Files:**
- Create: `backend/app/schemas/ballot_explain.py`

**Interfaces:**
- Consumes: nothing new
- Produces: `VoterContext(BaseModel)`, `ExplainRequest(BaseModel)`, `Citation(BaseModel)`, `BudgetShift(BaseModel)`, `ExplainResponse(BaseModel)`

- [ ] **Step 1: Write the schema module (no test — pure data classes, exercised by Task 9's API test)**

```python
# backend/app/schemas/ballot_explain.py
from pydantic import BaseModel


class VoterContext(BaseModel):
    """The subset of voter context Candid's RAG prompts need that
    billcheck's UserProfile doesn't collect. Passed directly on the
    explain request instead of extending UserProfile, to avoid a
    schema migration for two optional personalization fields."""

    housing_status: str = "other"  # "renter" | "owner" | "other"
    has_children: bool = False


class ExplainRequest(BaseModel):
    measure_id: str
    profile_id: str
    voter_context: VoterContext = VoterContext()


class Citation(BaseModel):
    chunk_id: str
    chunk_text: str
    source_url: str
    plain_translation: str
    relevance_score: float


class BudgetShift(BaseModel):
    category: str
    delta_pct: float
    delta_usd: float
    personal_annual_usd: float


class ExplainResponse(BaseModel):
    measure_id: str
    measure_title: str
    plain_english_summary: str
    personal_impact_statement: str
    citations: list[Citation]
    budget_shifts: list[BudgetShift]
    confidence_score: float
```

- [ ] **Step 2: Verify it imports cleanly**

Run: `cd backend && source venv/bin/activate && python -c "from app.schemas.ballot_explain import ExplainResponse; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add backend/app/schemas/ballot_explain.py
git commit -m "feat: add explain-pipeline request/response schemas"
```

---

## Task 4: In-memory TTL cache service

**Files:**
- Create: `backend/app/services/ballot_cache.py`
- Test: `backend/tests/test_ballot_cache.py`

**Interfaces:**
- Produces: `get_cache(key: str) -> str | None`, `set_cache(key: str, value: str, ttl: int = 3600) -> None`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ballot_cache.py
import time

from app.services.ballot_cache import get_cache, set_cache


def test_set_then_get_returns_value():
    set_cache("k1", "hello", ttl=60)
    assert get_cache("k1") == "hello"


def test_expired_entry_returns_none():
    set_cache("k2", "bye", ttl=0)
    time.sleep(0.01)
    assert get_cache("k2") is None


def test_missing_key_returns_none():
    assert get_cache("does-not-exist") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_cache.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement the cache**

```python
# backend/app/services/ballot_cache.py
"""In-process TTL cache for the ballot explain pipeline. billcheck has no
Redis; this mirrors Candid's cache.py interface (get/set with TTL,
degrade-gracefully-on-miss) with a plain dict instead. Not shared across
worker processes — fine for a single-process dev/demo deployment."""

import time

_store: dict[str, tuple[str, float]] = {}


def get_cache(key: str) -> str | None:
    entry = _store.get(key)
    if entry is None:
        return None
    value, expires_at = entry
    if time.monotonic() > expires_at:
        del _store[key]
        return None
    return value


def set_cache(key: str, value: str, ttl: int = 3600) -> None:
    _store[key] = (value, time.monotonic() + ttl)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_cache.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_cache.py backend/tests/test_ballot_cache.py
git commit -m "feat: add in-memory TTL cache for ballot explain responses"
```

---

## Task 5: Budget prediction service

**Files:**
- Create: `backend/app/services/ballot_budget_predict.py`
- Test: `backend/tests/test_ballot_budget_predict.py`

**Interfaces:**
- Consumes: `BudgetShift` from `app.schemas.ballot_explain`, model file at `app/ml_models/budget_regressor.pkl` (Task 1)
- Produces: `predict_budget_shifts(measure_id: str, state: str, measure_text: str) -> list[BudgetShift]`, `CATEGORIES: list[str]`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ballot_budget_predict.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_budget_predict.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Port the prediction service**

Port `CATEGORY_BUDGETS_BY_STATE`, `CATEGORY_KEYWORDS`, `_relevance_scores`, and `predict_budget_shifts` verbatim from Candid's `backend/ml/predict.py` and `backend/ml/features.py` (source: `/private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/backend/ml/predict.py`), adapted to:
- Load the model from `app/ml_models/budget_regressor.pkl` (Task 1's path)
- Return `app.schemas.ballot_explain.BudgetShift` instead of Candid's `models.BudgetShift`
- Drop the `user` personalization parameter for this task (income/housing multipliers move to the `/explain` endpoint in Task 9, applied on top of these city-wide shifts) — keep `personalize_shift`'s multiplier tables in this file since they're pure data, but expose it as a separate importable function `personalize_shift(delta_pct, base_usd, category, housing_status, income_bracket) -> float` (Candid's version took a `user` object; billcheck doesn't have that combined type, so pass the two fields it actually needs).

```python
# backend/app/services/ballot_budget_predict.py
"""Predicts city/state-wide and personal household budget impact for a
ballot measure, using a pre-trained linear regression (see
app/ml_models/budget_regressor.pkl) scaled by how relevant the measure's
text actually is to each spending category. Ported from Candid's
ml/predict.py + ml/features.py."""

import os
import pickle
import re

from app.schemas.ballot_explain import BudgetShift

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "ml_models", "budget_regressor.pkl")

CATEGORIES = ["housing", "education", "transportation", "public_safety", "environment"]

CATEGORY_BUDGETS_BY_STATE: dict[str, dict[str, int]] = {
    "CA": {"housing": 1065000000, "education": 1430000000, "transportation": 780000000, "public_safety": 1108000000, "environment": 435000000},
    "NY": {"housing": 1332000000, "education": 2304000000, "transportation": 1440000000, "public_safety": 1548000000, "environment": 576000000},
    "TX": {"housing": 372000000, "education": 868000000, "transportation": 775000000, "public_safety": 868000000, "environment": 217000000},
}
DEFAULT_BUDGETS = CATEGORY_BUDGETS_BY_STATE["CA"]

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

_model_data = None


def _load_model():
    global _model_data
    if _model_data is None:
        with open(MODEL_PATH, "rb") as f:
            _model_data = pickle.load(f)
    return _model_data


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


def _make_features(category: str, jurisdiction: str, state: str):
    # Matches the encoding used at training time in Candid's ml/train.py:
    # [category_enc, jurisdiction_enc, year_norm]. Category/jurisdiction
    # encodings are fixed label orderings baked into the pickled model's
    # training data, not re-derived at inference time.
    cat_enc = CATEGORIES.index(category) if category in CATEGORIES else 0
    jur_enc = 0 if jurisdiction == "state" else 1
    return [[cat_enc, jur_enc, 1.0]]


def personalize_shift(delta_pct: float, base_usd: int, category: str, housing_status: str, income_bracket: str) -> float:
    income_mult = INCOME_COEFFICIENTS.get(income_bracket, 1.0)
    housing_mult = RENTER_OWNER_COEFFICIENTS.get(category, {}).get(housing_status, 1.0)
    annual_share = base_usd * (delta_pct / 100) * income_mult * housing_mult / 300_000
    return round(annual_share, 2)


def predict_budget_shifts(measure_id: str, state: str = "CA", measure_text: str = "") -> list[BudgetShift]:
    category_budgets = CATEGORY_BUDGETS_BY_STATE.get(state, DEFAULT_BUDGETS)
    relevance = _relevance_scores(measure_text)

    try:
        data = _load_model()
        model = data["model"]
        use_model = True
    except FileNotFoundError:
        use_model = False

    shifts = []
    for cat in CATEGORIES:
        if use_model:
            jur = "state" if state in ["CA", "NY", "TX", "PA"] else "city"
            raw_delta = float(model.predict(_make_features(cat, jur, state))[0])
        else:
            raw_delta = 0.0

        rel = relevance.get(cat, 0.0)
        delta_pct = max(DELTA_PCT_MIN, min(DELTA_PCT_MAX, raw_delta * rel))
        delta_pct = round(delta_pct, 2)

        base_usd = category_budgets.get(cat, 500_000_000)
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_budget_predict.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_budget_predict.py backend/tests/test_ballot_budget_predict.py
git commit -m "feat: port budget shift prediction service"
```

---

## Task 6: Pinecone retrieval service

**Files:**
- Create: `backend/app/services/ballot_rag_retrieve.py`

**Interfaces:**
- Consumes: `Settings.pinecone_api_key`, `Settings.pinecone_host`, `Settings.pinecone_embedding_model` (Task 1)
- Produces: `retrieve_chunks(query: str, state: str, top_k: int = 8) -> list[dict]` where each dict has keys `chunk_id, chunk_text, source_url, state, category, measure_id, score`

- [ ] **Step 1: Implement (no unit test — requires a live Pinecone index; exercised end-to-end in Task 16 once real data is ingested)**

```python
# backend/app/services/ballot_rag_retrieve.py
"""Semantic retrieval of legislation chunks from Pinecone for the ballot
explain pipeline. Ported from Candid's rag/retrieve.py — the one part of
Candid's retrieval code that already used valid Pinecone API calls
(index.query), unlike measures.py/explain.py's ChromaDB-style .get(where=...)
calls, which don't exist on Pinecone's client (see design spec)."""

from app.core.config import Settings

_index = None
_model = None


def _get_index(settings: Settings):
    global _index
    if _index is None:
        from pinecone import Pinecone

        pc = Pinecone(api_key=settings.pinecone_api_key)
        _index = pc.Index(host=settings.pinecone_host)
    return _index


def _get_model(settings: Settings):
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(settings.pinecone_embedding_model)
    return _model


def retrieve_chunks(query: str, state: str, settings: Settings, top_k: int = 8) -> list[dict]:
    try:
        index = _get_index(settings)
        model = _get_model(settings)
        embedding = model.encode(query[:2000]).tolist()

        res = index.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter={"state": {"$eq": state}},
        )

        return [
            {
                "chunk_id": match.id,
                "chunk_text": (match.metadata or {}).get("text", ""),
                "source_url": (match.metadata or {}).get("source_url", ""),
                "state": (match.metadata or {}).get("state", ""),
                "category": (match.metadata or {}).get("category", ""),
                "measure_id": (match.metadata or {}).get("measure_id", ""),
                "score": match.score,
            }
            for match in res.matches
        ]
    except Exception:
        return []
```

- [ ] **Step 2: Verify it imports cleanly (Pinecone client isn't called until first use, so this doesn't need real network access)**

Run: `cd backend && source venv/bin/activate && python -c "from app.services.ballot_rag_retrieve import retrieve_chunks; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/ballot_rag_retrieve.py
git commit -m "feat: add Pinecone semantic retrieval service for ballot measures"
```

---

## Task 7: Groq rerank service

**Files:**
- Create: `backend/app/services/ballot_rag_rerank.py`
- Test: `backend/tests/test_ballot_rag_rerank.py`

**Interfaces:**
- Consumes: `Settings` (for `groq_api_key`, `groq_api_base_url`, `groq_model`), `extract_error_detail` from `app.services.llm_provider_utils`
- Produces: `async rerank_chunks(chunks: list[dict], voter_context: VoterContext, measure_title: str, settings: Settings, client: AsyncOpenAI | None = None) -> list[dict]`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ballot_rag_rerank.py
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.schemas.ballot_explain import VoterContext
from app.services.ballot_rag_rerank import rerank_chunks


def _mock_client(content: str):
    client = MagicMock()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    client.chat.completions.create = AsyncMock(return_value=response)
    return client


@pytest.mark.asyncio
async def test_reranks_and_keeps_top_four():
    chunks = [{"chunk_id": f"c{i}", "chunk_text": "text", "score": 0.5} for i in range(6)]
    scores = json.dumps([{"chunk_id": f"c{i}", "score": i / 10} for i in range(6)])
    client = _mock_client(scores)
    settings = Settings(groq_api_key="fake")

    result = await rerank_chunks(chunks, VoterContext(), "Test Measure", settings, client=client)

    assert len(result) == 4
    assert result[0]["chunk_id"] == "c5"  # highest score first


@pytest.mark.asyncio
async def test_empty_chunks_returns_empty():
    settings = Settings(groq_api_key="fake")
    result = await rerank_chunks([], VoterContext(), "Test Measure", settings, client=_mock_client("[]"))
    assert result == []


@pytest.mark.asyncio
async def test_malformed_json_falls_back_to_original_scores():
    chunks = [{"chunk_id": "c1", "chunk_text": "text", "score": 0.7}]
    client = _mock_client("not json")
    settings = Settings(groq_api_key="fake")

    result = await rerank_chunks(chunks, VoterContext(), "Test Measure", settings, client=client)

    assert result[0]["relevance_score"] == 0.7
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_rag_rerank.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement, reusing billcheck's AsyncOpenAI-against-Groq pattern**

```python
# backend/app/services/ballot_rag_rerank.py
"""Reranks retrieved legislation chunks by relevance to a specific voter's
profile, using the same Groq-via-OpenAI-SDK pattern as
app/services/impact_estimator.py. Prompt ported verbatim from Candid's
rag/rerank.py."""

import json

from openai import AsyncOpenAI

from app.core.config import Settings
from app.schemas.ballot_explain import VoterContext

RERANK_PROMPT = """You are evaluating how relevant a legislative text chunk is to a specific voter's profile.

Voter profile:
- Housing status: {housing_status}
- Has children: {has_children}

Ballot measure context: {measure_title}

Score each chunk 0.0-1.0:
- 1.0 = directly describes financial or lifestyle impact for this exact voter profile
- 0.5 = relevant to the measure but not specific to this voter type
- 0.0 = procedural/legal boilerplate with no voter-facing impact

Output ONLY a JSON array: [{{"chunk_id": "...", "score": 0.0}}]
No preamble, no markdown fences.

Chunks:
{chunks_json}"""


async def rerank_chunks(
    chunks: list[dict],
    voter_context: VoterContext,
    measure_title: str,
    settings: Settings,
    client: AsyncOpenAI | None = None,
) -> list[dict]:
    if not chunks:
        return []

    client = client or AsyncOpenAI(api_key=settings.groq_api_key, base_url=settings.groq_api_base_url)

    prompt = RERANK_PROMPT.format(
        housing_status=voter_context.housing_status,
        has_children=voter_context.has_children,
        measure_title=measure_title,
        chunks_json=json.dumps([{"chunk_id": c["chunk_id"], "chunk_text": c["chunk_text"][:300]} for c in chunks]),
    )

    score_map: dict[str, float] = {}
    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            max_tokens=512,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = (response.choices[0].message.content or "").strip()
        raw = raw.removeprefix("```json").removesuffix("```").strip()
        scores = json.loads(raw)
        score_map = {s["chunk_id"]: s["score"] for s in scores}
    except Exception:
        pass  # fall back to each chunk's own retrieval score below

    for chunk in chunks:
        fallback = chunk.get("relevance_score") or chunk.get("score", 0.5)
        chunk["relevance_score"] = score_map.get(chunk["chunk_id"], fallback)

    return sorted(chunks, key=lambda x: x["relevance_score"], reverse=True)[:4]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_rag_rerank.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_rag_rerank.py backend/tests/test_ballot_rag_rerank.py
git commit -m "feat: port Groq-based chunk reranking service"
```

---

## Task 8: Groq generate service

**Files:**
- Create: `backend/app/services/ballot_rag_generate.py`
- Test: `backend/tests/test_ballot_rag_generate.py`

**Interfaces:**
- Consumes: `Settings`, `VoterContext`, `BudgetShift`
- Produces: `async generate_explanation(measure_title: str, chunks: list[dict], voter_context: VoterContext, budget_shifts: list[BudgetShift], settings: Settings, client: AsyncOpenAI | None = None) -> dict`

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ballot_rag_generate.py
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.schemas.ballot_explain import BudgetShift, VoterContext
from app.services.ballot_rag_generate import generate_explanation


def _mock_client(content: str):
    client = MagicMock()
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    client.chat.completions.create = AsyncMock(return_value=response)
    return client


@pytest.mark.asyncio
async def test_parses_valid_json_response():
    content = (
        '{"plain_english_summary": "This bill funds housing.", '
        '"personal_impact_statement": "Could save you $200/yr.", '
        '"citations": [{"chunk_id": "c1", "plain_translation": "Simple explanation."}]}'
    )
    client = _mock_client(content)
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation(
        "Test Measure", [{"chunk_id": "c1", "chunk_text": "text"}], VoterContext(), [], settings, client=client
    )

    assert result["plain_english_summary"] == "This bill funds housing."
    assert result["citations"][0]["chunk_id"] == "c1"


@pytest.mark.asyncio
async def test_strips_markdown_fences():
    content = '```json\n{"plain_english_summary": "ok", "personal_impact_statement": "ok", "citations": []}\n```'
    client = _mock_client(content)
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation("Test", [], VoterContext(), [], settings, client=client)

    assert result["plain_english_summary"] == "ok"


@pytest.mark.asyncio
async def test_api_failure_returns_graceful_fallback():
    client = MagicMock()
    client.chat.completions.create = AsyncMock(side_effect=RuntimeError("boom"))
    settings = Settings(groq_api_key="fake")

    result = await generate_explanation("Test", [], VoterContext(), [], settings, client=client)

    assert "unavailable" in result["personal_impact_statement"].lower()
    assert result["citations"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_rag_generate.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement, prompt ported verbatim from Candid's rag/generate.py**

```python
# backend/app/services/ballot_rag_generate.py
"""Generates the final plain-English explanation for a ballot measure,
grounded in retrieved+reranked legislation chunks. Prompt and JSON-fence
stripping logic ported verbatim from Candid's rag/generate.py."""

import json

from openai import AsyncOpenAI

from app.core.config import Settings
from app.schemas.ballot_explain import BudgetShift, VoterContext

SYSTEM_PROMPT = """You are Candid — a nonpartisan civic guide helping everyday voters understand ballot measures.

Given legislation excerpts and a voter's personal profile, generate a structured explanation.

STRICT RULES:
1. Plain English only — no legalese, no jargon
2. Every factual claim must be traceable to a provided chunk (cite chunk_id)
3. Personal impact statement must include a dollar estimate when budget data supports it
4. Never recommend how to vote
5. Never editorialize or express political opinions
6. Max 3 sentences for plain_english_summary
7. Output ONLY valid JSON — no markdown fences, no preamble

Output schema:
{
  "plain_english_summary": "string (max 3 sentences)",
  "personal_impact_statement": "string (1 sentence with dollar estimate if possible)",
  "citations": [
    {"chunk_id": "string", "plain_translation": "string (1 sentence)"}
  ]
}"""


async def generate_explanation(
    measure_title: str,
    chunks: list[dict],
    voter_context: VoterContext,
    budget_shifts: list[BudgetShift],
    settings: Settings,
    client: AsyncOpenAI | None = None,
) -> dict:
    client = client or AsyncOpenAI(api_key=settings.groq_api_key, base_url=settings.groq_api_base_url)

    user_context = (
        f"Voter profile:\n- Housing: {voter_context.housing_status}\n"
        f"- Has children: {voter_context.has_children}\n\n"
        f"Predicted budget impact: {json.dumps([s.model_dump() for s in budget_shifts])}"
    )
    chunks_context = "\n\n".join(f"[CHUNK {c['chunk_id']}]\n{c['chunk_text']}" for c in chunks)

    try:
        response = await client.chat.completions.create(
            model=settings.groq_model,
            max_tokens=1024,
            temperature=0.3,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Measure: {measure_title}\n\n{user_context}\n\nLegislation excerpts:\n{chunks_context}"},
            ],
        )
    except Exception:
        return {
            "plain_english_summary": "AI explanation temporarily unavailable. Please try again shortly.",
            "personal_impact_statement": "Impact estimate unavailable.",
            "citations": [],
        }

    raw = (response.choices[0].message.content or "").strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(raw[start:end])
            except json.JSONDecodeError:
                pass
        return {
            "plain_english_summary": "Unable to generate explanation. Please try again.",
            "personal_impact_statement": "Impact data unavailable.",
            "citations": [],
        }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_rag_generate.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_rag_generate.py backend/tests/test_ballot_rag_generate.py
git commit -m "feat: port Groq-based explanation generation service"
```

---

## Task 9: Ballot API router + main.py wiring

**Files:**
- Create: `backend/app/api/ballot.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_ballot_api.py`

**Interfaces:**
- Consumes: everything from Tasks 2–8, plus `app.services.district_lookup.get_district_for_zip`, `app.core.database.get_session`, `app.schemas.user_profile.UserProfile`
- Produces: `GET /api/ballot/topics`, `GET /api/ballot/measures?zip=&topic=`, `POST /api/ballot/explain`

- [ ] **Step 1: Write the failing integration test**

```python
# backend/tests/test_ballot_api.py
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.schemas.ballot_measure import BallotMeasure
from app.schemas.user_profile import UserProfile


@pytest.fixture
def client():
    return TestClient(app)


def test_topics_endpoint_returns_seven_topics(client):
    response = client.get("/api/ballot/topics")
    assert response.status_code == 200
    assert len(response.json()) == 7


def test_measures_falls_back_to_sample_when_table_empty(client):
    response = client.get("/api/ballot/measures?zip=94601")
    assert response.status_code == 200
    body = response.json()
    assert len(body) > 0
    assert all("measure_id" in m for m in body)


def test_measures_returns_seeded_row_when_present(client, session: Session):
    session.add(
        BallotMeasure(
            id="ca-test-1",
            title="Test Measure",
            summary="A test measure summary.",
            full_text="SEC. 1. Test.",
            category="housing",
            state="CA",
        )
    )
    session.commit()

    response = client.get("/api/ballot/measures?zip=94601&topic=housing")

    assert response.status_code == 200
    body = response.json()
    assert any(m["measure_id"] == "ca-test-1" for m in body)


def test_explain_returns_graceful_fallback_for_unknown_measure(client, session: Session):
    profile = UserProfile(
        zip_code="94601",
        income_range="50k_to_75k",
        filing_status="single",
        student_status="not_a_student",
        loan_status="no_loans",
    )
    session.add(profile)
    session.commit()

    response = client.post(
        "/api/ballot/explain",
        json={"measure_id": "does-not-exist", "profile_id": profile.id},
    )

    assert response.status_code == 404
```

Note: this test assumes a `session` fixture already exists in `backend/tests/conftest.py` (used by the other `*_api.py` tests) that provides an isolated test database session and overrides `get_session`. Check `conftest.py` for its exact name/signature before writing this test and match it — do not introduce a second fixture.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_api.py -v`
Expected: FAIL — `/api/ballot/topics` returns 404 (router not registered yet)

- [ ] **Step 3: Implement the router**

```python
# backend/app/api/ballot.py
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
]


@router.get("/topics", response_model=list[Topic])
async def list_topics() -> list[Topic]:
    return TOPICS


@router.get("/measures", response_model=list[Measure])
async def list_measures(
    zip: str = Query(default="94601"),
    topic: str | None = Query(default=None),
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
        if topic:
            return [m for m in SAMPLE_MEASURES if m.category == topic]
        return SAMPLE_MEASURES

    return [
        Measure(
            measure_id=row.id,
            title=row.title,
            summary=row.summary,
            category=row.category,
            personal_annual_usd=CATEGORY_IMPACT.get(row.category, 0.0),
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
        raise HTTPException(status_code=404, detail=f"No ballot measure found with id {req.measure_id!r}")

    cache_key = f"ballot-explain:{req.measure_id}:{profile.id}:{req.voter_context.housing_status}"
    cached = get_cache(cache_key)
    if cached:
        return ExplainResponse.model_validate_json(cached)

    chunks = retrieve_chunks(row.full_text, row.state, settings)
    ranked_chunks = await rerank_chunks(chunks, req.voter_context, row.title, settings)
    if not ranked_chunks:
        ranked_chunks = [{"chunk_id": "measure-text", "chunk_text": row.full_text[:2000], "source_url": row.source_url, "relevance_score": 1.0}]

    city_shifts = predict_budget_shifts(req.measure_id, state=row.state, measure_text=row.full_text)
    budget_shifts = [
        s.model_copy(
            update={
                "personal_annual_usd": personalize_shift(
                    s.delta_pct, int(s.delta_usd / (s.delta_pct / 100)) if s.delta_pct else 0,
                    s.category, req.voter_context.housing_status, profile.income_range,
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
```

- [ ] **Step 4: Register the router in main.py**

In `backend/app/main.py`, add the import alongside the existing router imports:

```python
from app.api.ballot import router as ballot_router
```

And add alongside the existing `app.include_router(...)` calls:

```python
app.include_router(ballot_router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_api.py -v`
Expected: PASS (4 tests). If `test_explain_returns_graceful_fallback_for_unknown_measure` fails on something other than the 404 (e.g. a fixture mismatch), check `conftest.py`'s actual fixture name/signature and adjust the test — don't change the router to work around a test-only issue.

- [ ] **Step 6: Run full backend test suite to check for regressions**

Run: `cd backend && source venv/bin/activate && pytest -v`
Expected: all tests pass, including the pre-existing ones.

- [ ] **Step 7: Commit**

```bash
git add backend/app/api/ballot.py backend/app/main.py backend/tests/test_ballot_api.py
git commit -m "feat: add ballot measures API router (topics, measures, explain)"
```

---

## Task 10: OpenStates ingestion script

**Files:**
- Create: `backend/app/services/ballot_openstates_ingest.py`
- Test: `backend/tests/test_ballot_openstates_ingest.py`

**Interfaces:**
- Consumes: `Settings.openstates_api_key`, `Settings.openstates_api_base_url` (already exist), `BallotMeasure` (Task 2), Pinecone index (Task 6's `_get_index`)
- Produces: `chunk_bill_text(text: str, min_tokens: int = 100, max_tokens: int = 800, overlap: int = 100) -> list[str]`, `async ingest_state(state: str, session: Session, settings: Settings, max_bills: int = 100) -> int`

- [ ] **Step 1: Write the failing test for the pure chunking function**

```python
# backend/tests/test_ballot_openstates_ingest.py
from app.services.ballot_openstates_ingest import chunk_bill_text


def test_short_text_becomes_single_chunk():
    text = "SECTION 1. This is a short bill about housing."
    chunks = chunk_bill_text(text, min_tokens=1)
    assert len(chunks) == 1


def test_splits_at_section_boundaries():
    text = "SECTION 1. First part about housing.\n\nSECTION 2. Second part about transit."
    chunks = chunk_bill_text(text, min_tokens=1)
    assert len(chunks) == 2
    assert "housing" in chunks[0]
    assert "transit" in chunks[1]


def test_discards_boilerplate_shorter_than_minimum():
    text = "SECTION 1. Short.\n\nSECTION 2. " + ("This is a substantive section about housing policy. " * 30)
    chunks = chunk_bill_text(text, min_tokens=20)
    assert len(chunks) == 1
    assert "housing policy" in chunks[0]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_openstates_ingest.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement chunking + ingestion**

Chunking strategy ported from Candid's `CANDID.md` spec (section-boundary-first, 800-token max with 100-token overlap, 100-token minimum) — the actual runtime code, not just the doc, since Candid's OpenStates scraper never fully implemented this and the doc is the more precise spec to follow here.

```python
# backend/app/services/ballot_openstates_ingest.py
"""One-time/periodic ingestion: pulls CA state legislation from OpenStates,
chunks it at section boundaries, embeds each chunk locally with
sentence-transformers, and upserts into both Pinecone (for semantic
retrieval) and the BallotMeasure SQLite table (for listing/filtering).

Run manually — not triggered on backend startup, since it spends OpenStates
API calls and Pinecone writes:

    cd backend && source venv/bin/activate
    python -m app.services.ballot_openstates_ingest --state CA --max-bills 100
"""

import argparse
import asyncio
import re

import httpx
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import engine
from app.schemas.ballot_measure import BallotMeasure

_SECTION_RE = re.compile(r"(?=^SEC(?:TION)?\.?\s+\d+\.)", re.MULTILINE | re.IGNORECASE)


def chunk_bill_text(text: str, min_tokens: int = 100, max_tokens: int = 800, overlap: int = 100) -> list[str]:
    """Split at SECTION/SEC. boundaries; further split any section over
    max_tokens words with overlap-token overlap; drop chunks under
    min_tokens words (usually boilerplate headers). Token count
    approximated as whitespace-split word count."""
    sections = [s.strip() for s in _SECTION_RE.split(text) if s.strip()]
    if not sections:
        sections = [text.strip()]

    chunks: list[str] = []
    for section in sections:
        words = section.split()
        if len(words) <= max_tokens:
            if len(words) >= min_tokens:
                chunks.append(section)
            continue
        start = 0
        while start < len(words):
            end = min(start + max_tokens, len(words))
            piece = " ".join(words[start:end])
            if len(piece.split()) >= min_tokens:
                chunks.append(piece)
            if end == len(words):
                break
            start = end - overlap

    return chunks or [text.strip()]


def _category_for_bill(subjects: list[str]) -> str:
    subject_text = " ".join(subjects).lower()
    mapping = {
        "housing": ["housing", "rent", "tenant"],
        "education": ["education", "school"],
        "transportation": ["transportation", "transit"],
        "public_safety": ["public safety", "crime", "police"],
        "environment": ["environment", "climate", "energy"],
        "healthcare": ["health"],
        "economy": ["labor", "commerce", "business"],
    }
    for category, keywords in mapping.items():
        if any(kw in subject_text for kw in keywords):
            return category
    return "other"


async def ingest_state(state: str, session: Session, settings: Settings, max_bills: int = 100) -> int:
    from sentence_transformers import SentenceTransformer

    from pinecone import Pinecone

    pc = Pinecone(api_key=settings.pinecone_api_key)
    index = pc.Index(host=settings.pinecone_host)
    model = SentenceTransformer(settings.pinecone_embedding_model)

    ingested = 0
    async with httpx.AsyncClient(base_url=settings.openstates_api_base_url, timeout=30.0) as client:
        response = await client.get(
            "/bills",
            params={"jurisdiction": state, "per_page": max_bills, "include": "abstracts"},
            headers={"X-API-KEY": settings.openstates_api_key},
        )
        response.raise_for_status()
        results = response.json().get("results", [])

        for bill in results:
            measure_id = f"{state.lower()}-{bill['identifier'].lower().replace(' ', '-')}"
            title = bill.get("title", "")
            abstracts = bill.get("abstracts") or []
            full_text = abstracts[0]["abstract"] if abstracts else title
            category = _category_for_bill(bill.get("subject", []))

            session.merge(
                BallotMeasure(
                    id=measure_id,
                    title=title,
                    summary=full_text[:400],
                    full_text=full_text,
                    category=category,
                    state=state,
                    jurisdiction="state",
                    source_url=bill.get("openstates_url", ""),
                )
            )

            chunks = chunk_bill_text(full_text)
            if chunks:
                embeddings = model.encode(chunks, normalize_embeddings=True, batch_size=32).tolist()
                index.upsert(
                    vectors=[
                        {
                            "id": f"{measure_id}-{i}",
                            "values": emb,
                            "metadata": {
                                "text": chunk,
                                "source_url": bill.get("openstates_url", ""),
                                "state": state,
                                "category": category,
                                "measure_id": measure_id,
                            },
                        }
                        for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
                    ]
                )
            ingested += 1

        session.commit()

    return ingested


def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="CA")
    parser.add_argument("--max-bills", type=int, default=100)
    args = parser.parse_args()

    settings = get_settings()
    with Session(engine) as session:
        count = asyncio.run(ingest_state(args.state, session, settings, max_bills=args.max_bills))
    print(f"Ingested {count} bills for {args.state}")


if __name__ == "__main__":
    _main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && source venv/bin/activate && pytest tests/test_ballot_openstates_ingest.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ballot_openstates_ingest.py backend/tests/test_ballot_openstates_ingest.py
git commit -m "feat: add OpenStates ingestion script with section-boundary chunking"
```

---

## Task 11: Frontend Tailwind + shadcn/ui foundation

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/tailwind.config.js`
- Create: `frontend/postcss.config.js`
- Create: `frontend/src/ballot.css`
- Create: `frontend/src/lib/utils.ts`
- Create: `frontend/src/components/ui/button.tsx`
- Create: `frontend/src/components/ui/card.tsx`
- Create: `frontend/src/components/ui/badge.tsx`
- Create: `frontend/src/components/ui/progress.tsx`
- Create: `frontend/src/components/ui/sheet.tsx`
- Modify: `frontend/index.html`

**Interfaces:**
- Produces: `cn(...inputs: ClassValue[]) -> string`, `Button`, `Card`/`CardHeader`/`CardContent`, `Badge`, `Progress`, `Sheet`/`SheetContent`/`SheetTrigger` — all imported by Tasks 13–14.

- [ ] **Step 1: Install dependencies**

```bash
cd /Users/paurushjain/Documents/CAchallenge/frontend
npm install @radix-ui/react-dialog @radix-ui/react-progress @radix-ui/react-slot class-variance-authority clsx tailwind-merge lucide-react recharts
npm install -D tailwindcss postcss autoprefixer
```

- [ ] **Step 2: Create Tailwind config scoped to avoid clobbering existing plain-CSS pages**

```js
// frontend/tailwind.config.js
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/components/BallotMeasure*.tsx", "./src/components/ui/**/*.tsx", "./src/ballot.css"],
  theme: {
    extend: {
      colors: {
        border: "hsl(var(--ballot-border))",
        background: "hsl(var(--ballot-background))",
        primary: { DEFAULT: "hsl(var(--ballot-primary))", foreground: "hsl(var(--ballot-primary-foreground))" },
        secondary: { DEFAULT: "hsl(var(--ballot-secondary))", foreground: "hsl(var(--ballot-secondary-foreground))" },
        accent: { DEFAULT: "hsl(var(--ballot-accent))", foreground: "hsl(var(--ballot-accent-foreground))" },
        destructive: { DEFAULT: "hsl(var(--ballot-destructive))", foreground: "hsl(var(--ballot-destructive-foreground))" },
        input: "hsl(var(--ballot-input))",
        ring: "hsl(var(--ballot-ring))",
      },
      borderRadius: { lg: "0.75rem", md: "0.5rem", sm: "0.375rem" },
    },
  },
  plugins: [],
};
```

```js
// frontend/postcss.config.js
export default {
  plugins: { tailwindcss: {}, autoprefixer: {} },
};
```

- [ ] **Step 3: Create the scoped stylesheet with Candid's category palette as CSS variables**

```css
/* frontend/src/ballot.css */
@tailwind base;
@tailwind components;
@tailwind utilities;

/* Scoped to .ballot-scope so Tailwind's base reset doesn't affect the
   rest of billcheck's plain-CSS pages. Values are Candid's "Paper &
   Pastels" system, ported as HSL for Tailwind's opacity utilities. */
.ballot-scope {
  --ballot-background: 48 33% 97%;
  --ballot-border: 40 20% 88%;
  --ballot-primary: 245 58% 51%;
  --ballot-primary-foreground: 0 0% 100%;
  --ballot-secondary: 40 30% 94%;
  --ballot-secondary-foreground: 240 10% 20%;
  --ballot-accent: 40 30% 92%;
  --ballot-accent-foreground: 240 10% 20%;
  --ballot-destructive: 0 65% 55%;
  --ballot-destructive-foreground: 0 0% 100%;
  --ballot-input: 40 20% 88%;
  --ballot-ring: 245 58% 51%;

  font-family: "Newsreader", Georgia, serif;
}

.ballot-scope h1, .ballot-scope h2, .ballot-scope h3 {
  font-family: "Syne", var(--font-display), sans-serif;
}

.ballot-category-housing { --category-color: #8b7fd6; }
.ballot-category-education { --category-color: #e0a95c; }
.ballot-category-transportation { --category-color: #5cb894; }
.ballot-category-public_safety { --category-color: #d67f7f; }
.ballot-category-environment { --category-color: #7fb894; }
.ballot-category-healthcare { --category-color: #7fa8d6; }
.ballot-category-economy { --category-color: #d6c25c; }
.ballot-category-other { --category-color: #a8a8a8; }
```

- [ ] **Step 4: Port the `cn()` utility**

```typescript
// frontend/src/lib/utils.ts
import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
```

- [ ] **Step 5: Port the 5 shadcn primitives verbatim from Candid**

Copy these files as-is (only import path adjusted from `@/lib/utils` to relative `../../lib/utils`, since billcheck's Vite config has no `@` path alias configured):
- `frontend/src/components/ui/button.tsx` ← Candid's `frontend/components/ui/button.tsx`
- `frontend/src/components/ui/card.tsx` ← Candid's `frontend/components/ui/card.tsx`
- `frontend/src/components/ui/badge.tsx` ← Candid's `frontend/components/ui/badge.tsx`
- `frontend/src/components/ui/progress.tsx` ← Candid's `frontend/components/ui/progress.tsx`
- `frontend/src/components/ui/sheet.tsx` ← Candid's `frontend/components/ui/sheet.tsx`

Source directory: `/private/tmp/claude-501/-Users-paurushjain/0ac926c0-d8a6-4c9d-a1fa-fffdf51bbdc1/scratchpad/candid/IrvineHacksCandid-main/frontend/components/ui/`

- [ ] **Step 6: Add Syne + Newsreader fonts**

In `frontend/index.html`, change the Google Fonts `<link>` to add the two new families alongside the existing ones (don't remove Plus Jakarta Sans/Instrument Serif/JetBrains Mono — those are still used by the rest of the app):

```html
    <link
      href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,600&family=Instrument+Serif:ital@1&family=JetBrains+Mono:wght@400;500;600&family=Syne:wght@700;800&family=Newsreader:ital@0;1&display=swap"
      rel="stylesheet"
    />
```

- [ ] **Step 7: Verify the dev build still compiles**

Run: `cd frontend && npm run build`
Expected: builds successfully (shadcn primitives aren't imported by any page yet, so this just confirms Tailwind/PostCSS config is valid).

- [ ] **Step 8: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/tailwind.config.js frontend/postcss.config.js frontend/src/ballot.css frontend/src/lib/utils.ts frontend/src/components/ui/ frontend/index.html
git commit -m "feat: add Tailwind and shadcn/ui primitives for Ballot Measures UI"
```

---

## Task 12: Frontend ballot types + API client

**Files:**
- Create: `frontend/src/types/ballot.ts`
- Create: `frontend/src/api/ballot.ts`

**Interfaces:**
- Consumes: `API_BASE_URL`, `parseOrThrow` from `frontend/src/api/http.ts`
- Produces: `Topic`, `Measure`, `Citation`, `BudgetShift`, `ExplainResponse`, `VoterContext` types; `fetchBallotTopics()`, `fetchBallotMeasures(zip, topic?)`, `postBallotExplain(measureId, profileId, voterContext?)`

- [ ] **Step 1: Write the types**

```typescript
// frontend/src/types/ballot.ts
export interface Topic {
  id: string;
  label: string;
  icon: string;
}

export interface Measure {
  measure_id: string;
  title: string;
  summary: string;
  category: string;
  personal_annual_usd: number;
}

export interface VoterContext {
  housing_status: "renter" | "owner" | "other";
  has_children: boolean;
}

export interface Citation {
  chunk_id: string;
  chunk_text: string;
  source_url: string;
  plain_translation: string;
  relevance_score: number;
}

export interface BudgetShift {
  category: string;
  delta_pct: number;
  delta_usd: number;
  personal_annual_usd: number;
}

export interface ExplainResponse {
  measure_id: string;
  measure_title: string;
  plain_english_summary: string;
  personal_impact_statement: string;
  citations: Citation[];
  budget_shifts: BudgetShift[];
  confidence_score: number;
}
```

- [ ] **Step 2: Write the API client, following `frontend/src/api/bills.ts`'s pattern**

```typescript
// frontend/src/api/ballot.ts
import { API_BASE_URL, parseOrThrow } from "./http";
import type { ExplainResponse, Measure, Topic, VoterContext } from "../types/ballot";

export async function fetchBallotTopics(): Promise<Topic[]> {
  const response = await fetch(`${API_BASE_URL}/api/ballot/topics`);
  return (await parseOrThrow(response)) as Topic[];
}

export async function fetchBallotMeasures(zip: string, topic?: string): Promise<Measure[]> {
  const params = new URLSearchParams({ zip });
  if (topic) params.set("topic", topic);
  const response = await fetch(`${API_BASE_URL}/api/ballot/measures?${params.toString()}`);
  return (await parseOrThrow(response)) as Measure[];
}

export async function postBallotExplain(
  measureId: string,
  profileId: string,
  voterContext?: VoterContext,
): Promise<ExplainResponse> {
  const response = await fetch(`${API_BASE_URL}/api/ballot/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      measure_id: measureId,
      profile_id: profileId,
      ...(voterContext ? { voter_context: voterContext } : {}),
    }),
  });
  return (await parseOrThrow(response)) as ExplainResponse;
}
```

- [ ] **Step 3: Verify it type-checks**

Run: `cd frontend && npx tsc -b`
Expected: no errors

- [ ] **Step 4: Commit**

```bash
git add frontend/src/types/ballot.ts frontend/src/api/ballot.ts
git commit -m "feat: add ballot measures TypeScript types and API client"
```

---

## Task 13: Ballot Measures list page + nav wiring

**Files:**
- Create: `frontend/src/components/BallotMeasuresPage.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: `fetchBallotTopics`, `fetchBallotMeasures` (Task 12), `Card`/`CardContent`, `Badge` (Task 11)
- Produces: default-exported `BallotMeasuresPage` component with prop `onSelectMeasure: (measureId: string) => void`

- [ ] **Step 1: Write the list page**

```tsx
// frontend/src/components/BallotMeasuresPage.tsx
import { useEffect, useState } from "react";
import { fetchBallotMeasures, fetchBallotTopics } from "../api/ballot";
import { Badge } from "./ui/badge";
import { Card, CardContent } from "./ui/card";
import type { Measure, Topic } from "../types/ballot";

interface BallotMeasuresPageProps {
  onSelectMeasure: (measureId: string) => void;
}

export function BallotMeasuresPage({ onSelectMeasure }: BallotMeasuresPageProps) {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<string | undefined>(undefined);
  const [measures, setMeasures] = useState<Measure[]>([]);
  const [zip, setZip] = useState("94601");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchBallotTopics().then(setTopics).catch(() => setTopics([]));
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchBallotMeasures(zip, selectedTopic)
      .then(setMeasures)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load measures"))
      .finally(() => setLoading(false));
  }, [zip, selectedTopic]);

  return (
    <div className="ballot-scope">
      <h1 className="text-3xl font-bold mb-2">Ballot Measures</h1>
      <p className="text-sm mb-6 opacity-70">Legislation relevant to your ZIP code, in plain English.</p>

      <div className="flex gap-3 mb-4 flex-wrap items-center">
        <input
          value={zip}
          onChange={(e) => setZip(e.target.value)}
          placeholder="ZIP code"
          className="border rounded-md px-3 py-2 text-sm w-32"
          maxLength={5}
        />
        <button
          type="button"
          onClick={() => setSelectedTopic(undefined)}
          className={`text-xs px-3 py-1.5 rounded-full border ${selectedTopic === undefined ? "bg-primary text-primary-foreground" : ""}`}
        >
          All
        </button>
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            onClick={() => setSelectedTopic(topic.id)}
            className={`text-xs px-3 py-1.5 rounded-full border ballot-category-${topic.id} ${selectedTopic === topic.id ? "bg-primary text-primary-foreground" : ""}`}
          >
            {topic.label}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm opacity-60">Loading measures…</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        {measures.map((measure) => (
          <Card
            key={measure.measure_id}
            className={`cursor-pointer hover:shadow-md transition-shadow ballot-category-${measure.category}`}
            onClick={() => onSelectMeasure(measure.measure_id)}
          >
            <CardContent className="p-5">
              <Badge className="mb-2">{measure.category.replace("_", " ")}</Badge>
              <h3 className="font-semibold text-lg mb-1">{measure.title}</h3>
              <p className="text-sm opacity-70 line-clamp-3">{measure.summary}</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Wire into App.tsx as a new lazy-loaded tab**

In `frontend/src/App.tsx`, add the lazy import alongside `MapsPage`'s:

```typescript
const BallotMeasuresPage = lazy(() =>
  import("./components/BallotMeasuresPage").then((m) => ({ default: m.BallotMeasuresPage })),
);
const BallotMeasureDetail = lazy(() =>
  import("./components/BallotMeasureDetail").then((m) => ({ default: m.BallotMeasureDetail })),
);
```

Update the `Tab` type and `NAV_ITEMS`:

```typescript
type Tab = "landing" | "representatives" | "maps" | "profile" | "ballot";

const NAV_ITEMS: { tab: Tab; label: string }[] = [
  { tab: "landing", label: "Home" },
  { tab: "profile", label: "My ballot" },
  { tab: "ballot", label: "Ballot Measures" },
  { tab: "representatives", label: "Representatives" },
  { tab: "maps", label: "Maps" },
];
```

Add state for the selected measure and the tab's render branch, inside the `App` function:

```typescript
const [selectedMeasureId, setSelectedMeasureId] = useState<string | null>(null);
```

```tsx
{tab === "ballot" && (
  <Suspense fallback={<div className="bill-browser__panel">Loading ballot measures…</div>}>
    {selectedMeasureId ? (
      <BallotMeasureDetail measureId={selectedMeasureId} onBack={() => setSelectedMeasureId(null)} />
    ) : (
      <BallotMeasuresPage onSelectMeasure={setSelectedMeasureId} />
    )}
  </Suspense>
)}
```

- [ ] **Step 3: Verify it type-checks (will fail until Task 14 creates BallotMeasureDetail — that's expected and fixed by the next task)**

Run: `cd frontend && npx tsc -b`
Expected: FAIL — `Cannot find module './components/BallotMeasureDetail'` (resolved in Task 14)

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/BallotMeasuresPage.tsx frontend/src/App.tsx
git commit -m "feat: add Ballot Measures list page and nav tab"
```

---

## Task 14: Ballot Measure detail page

**Files:**
- Create: `frontend/src/components/BallotMeasureDetail.tsx`

**Interfaces:**
- Consumes: `postBallotExplain` (Task 12), `Card`, `Badge`, `Progress`, `Sheet`/`SheetContent`/`SheetTrigger` (Task 11), Recharts `BarChart`
- Produces: default-exported `BallotMeasureDetail` component with props `{ measureId: string; onBack: () => void }`

- [ ] **Step 1: Write the detail page**

Note: `postBallotExplain` requires a `profileId`. billcheck stores the active profile id in `localStorage` after `ProfileForm` submission — check `frontend/src/components/ProfileForm.tsx` for the exact key name it writes to (likely something like `"billcheck:profileId"` or similar) and use that same key here rather than guessing a new one.

```tsx
// frontend/src/components/BallotMeasureDetail.tsx
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { postBallotExplain } from "../api/ballot";
import { Badge } from "./ui/badge";
import { Card, CardContent } from "./ui/card";
import { Progress } from "./ui/progress";
import { Sheet, SheetContent, SheetTrigger } from "./ui/sheet";
import type { Citation, ExplainResponse } from "../types/ballot";

interface BallotMeasureDetailProps {
  measureId: string;
  onBack: () => void;
}

function formatDollar(n: number): string {
  const sign = n >= 0 ? "+" : "-";
  return `${sign}$${Math.abs(Math.round(n)).toLocaleString()}/yr`;
}

function CitationRow({ citation }: { citation: Citation }) {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <button type="button" className="text-left w-full p-3 border rounded-md hover:bg-secondary/50 mb-2">
          <p className="text-sm">{citation.plain_translation}</p>
          <Progress value={citation.relevance_score * 100} className="h-1 mt-2" />
        </button>
      </SheetTrigger>
      <SheetContent>
        <h3 className="font-semibold mb-3">Source text</h3>
        <pre className="text-xs bg-secondary/50 p-3 rounded-md whitespace-pre-wrap mb-4">{citation.chunk_text}</pre>
        <p className="text-sm mb-4">{citation.plain_translation}</p>
        {citation.source_url && (
          <a href={citation.source_url} target="_blank" rel="noreferrer" className="text-sm underline">
            View full source →
          </a>
        )}
      </SheetContent>
    </Sheet>
  );
}

export function BallotMeasureDetail({ measureId, onBack }: BallotMeasureDetailProps) {
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const profileId = localStorage.getItem("billcheck:profileId");
    if (!profileId) {
      setError("Set up your profile first (\"My ballot\" tab) to see a personalized explanation.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    postBallotExplain(measureId, profileId)
      .then(setExplanation)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load explanation"))
      .finally(() => setLoading(false));
  }, [measureId]);

  return (
    <div className="ballot-scope">
      <button type="button" onClick={onBack} className="text-sm mb-4 underline">
        ← Back to measures
      </button>

      {loading && <p className="text-sm opacity-60">Generating your personalized explanation…</p>}
      {error && <p className="text-sm text-destructive">{error}</p>}

      {explanation && (
        <>
          <h1 className="text-2xl font-bold mb-1">{explanation.measure_title}</h1>
          <Badge className="mb-4">Confidence: {Math.round(explanation.confidence_score * 100)}%</Badge>

          <Card className="mb-4">
            <CardContent className="p-5">
              <p className="mb-3">{explanation.plain_english_summary}</p>
              <p className="text-sm font-medium">{explanation.personal_impact_statement}</p>
            </CardContent>
          </Card>

          <h2 className="text-lg font-semibold mb-2">Sources</h2>
          <div className="mb-6">
            {explanation.citations.map((citation) => (
              <CitationRow key={citation.chunk_id} citation={citation} />
            ))}
          </div>

          <h2 className="text-lg font-semibold mb-2">Budget impact</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={explanation.budget_shifts}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip formatter={(value: number) => formatDollar(value)} />
                <Bar dataKey="personal_annual_usd" fill="#8b7fd6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Verify it type-checks together with Task 13**

Run: `cd frontend && npx tsc -b`
Expected: no errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/BallotMeasureDetail.tsx
git commit -m "feat: add ballot measure detail page with citations and budget chart"
```

---

## Task 15: Run locally end-to-end and verify

**Files:** none (verification only)

- [ ] **Step 1: Start the backend**

```bash
cd /Users/paurushjain/Documents/CAchallenge/backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000
```

Expected: `Application startup complete.` with no import errors.

- [ ] **Step 2: In a second terminal, verify the new endpoints respond**

```bash
curl -s http://localhost:8000/api/ballot/topics | head -c 300
curl -s "http://localhost:8000/api/ballot/measures?zip=94601" | head -c 300
```

Expected: JSON arrays (topics list, sample measures — real ingested data won't appear until Task 10's ingestion script has been run separately).

- [ ] **Step 3: Start the frontend**

```bash
cd /Users/paurushjain/Documents/CAchallenge/frontend && npm run dev
```

Expected output includes a line like `Local:   http://localhost:5173/` — that's the link to give the user.

- [ ] **Step 4: Manual check in browser**

Open the printed localhost URL, click the new "Ballot Measures" tab, confirm the sample measures render with category badges, click into one, confirm it either shows an explanation (if a profile exists in localStorage) or the "set up your profile first" message.

- [ ] **Step 5: Report the localhost link to the user**

No commit for this task — it's verification only. Report back: "Backend running at http://localhost:8000, frontend at http://localhost:5173 — Ballot Measures tab is live with sample data. Real state legislation needs the OpenStates ingestion script run once (Task 10's `python -m app.services.ballot_openstates_ingest`)."

---

## Self-Review Notes

- **Spec coverage:** All sections of the design spec are covered — schemas (Tasks 2–3), cache (4), budget prediction (5), Pinecone retrieval (6), Groq rerank/generate (7–8), API router with the SQLite-not-ChromaDB fix (9), OpenStates ingestion with real chunking (10), Tailwind/shadcn foundation (11), frontend types/API/pages (12–14), local verification (15).
- **Deviation from spec, called out explicitly:** Task 9's budget-shift personalization recomputes `base_usd` from `delta_usd / (delta_pct / 100)` to call `personalize_shift` — this is a minor awkwardness from splitting `predict_budget_shifts` (Task 5, no `user` param) apart from personalization (applied in Task 9, where `profile` is available). Flagged here rather than hidden: acceptable for now, but if `delta_pct` is ever exactly `0`, the division is skipped via the ternary guard already in the code.
- **Type consistency checked:** `BudgetShift`, `Citation`, `ExplainResponse`, `VoterContext`, `Measure`, `Topic` field names match exactly between backend Pydantic schemas (Tasks 2–3) and frontend TypeScript types (Task 12). `personalize_shift`'s signature is consistent between its definition (Task 5) and call site (Task 9).
- **Known open item carried from the spec:** ingestion is manual, not automatic — Task 10's script must be run once by the user for real data to appear; Task 15 surfaces this explicitly rather than letting the user assume sample data is real.
