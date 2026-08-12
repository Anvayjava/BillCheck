# Ballot Measures + RAG Explain — Design Spec

Date: 2026-08-11
Status: proposed
Source: porting features from the "Candid" hackathon project (`IrvineHacksCandid-main.zip`) into billcheck

## Goal

Add a **Ballot Measures** tab to billcheck: a list of state (and federal) legislation
relevant to the user's ZIP, each with a personalized plain-English explanation,
grounded citations back to real bill text, and a predicted household budget impact —
ported from Candid's `measures`/`explain` pipeline.

Out of scope for this spec (separate phases, tracked in the phase plan already agreed
with the user): 3D map (on hold — no Mapbox token), Races/candidate pages, Follow-the-Money,
Impact Simulator.

## Decisions already made with the user

- Full port, no filtering for "fake data" concerns — the user has overridden that
  concern and wants Candid's features brought over as designed.
- New top-level nav tab, not merged into an existing tab.
- New external services stood up for real: Pinecone (index `billcheck-rk1s577`,
  host saved as `PINECONE_HOST`), OpenStates (key saved). Groq was already present.
- Backend merges into billcheck's existing FastAPI app structure
  (`app/api`, `app/schemas`, `app/services`), not kept as a separate mounted app.
- Visual style: adopt Candid's system (Syne + Newsreader fonts, pastel category
  palette) rather than re-skinning to billcheck's current near-black/blue-accent look.

## One required deviation from "copy as-is", and why

Candid's `measures.py` and `explain.py` call `collection.get(where=..., limit=...,
include=["metadatas","documents"])` — that is ChromaDB's query API. But
`rag/retrieve.py`'s `get_collection()` actually returns a **Pinecone** `Index` object
(`pc.Index(host=...)`), which has no `.get(where=...)` method. In the original repo
this throws `AttributeError` on every call, is swallowed by a bare `except Exception:
return []`, and the endpoint silently falls back to `SAMPLE_MEASURES` (hardcoded fake
data) every single time — it never actually reads from Pinecone.

Copying this verbatim would ship a feature that always shows the same 8 sample
measures no matter what's ingested. Since the user's intent is a working feature
(not a literal-bytes copy), this spec replaces those calls with real Pinecone calls:
- **List/filter** (`measures.py`'s `_query_measures`): Pinecone has no metadata-only
  "get all matching" call without a vector, so we do a filtered `index.query()` with a
  neutral/zero-ish query vector is unreliable — instead we maintain a small SQLite
  table (`ballot_measure` — see below) as the system of record for listing/filtering,
  and use Pinecone only for the semantic chunk retrieval inside `/explain`. This is
  more reliable than trying to force Pinecone into a role it doesn't support, and
  matches how billcheck already treats Postgres/SQLite as the source of truth for
  `Bill` (see `app/schemas/bill.py`).
- **Single measure lookup** (`explain.py`'s `_lookup_measure`): same — read from the
  SQLite `ballot_measure` table by `measure_id`.
- **Chunk retrieval for RAG** (`retrieve.py`'s `retrieve_chunks`): unchanged in
  spirit — this one already correctly uses `index.query(vector=..., top_k=...,
  include_metadata=True)`, which is valid Pinecone usage. Ported as-is, just
  relocated into billcheck's service layer.

Everything else — the Groq-based reranker prompt, the Groq-based generation prompt
and its strict JSON-only/no-recommendation/max-3-sentence rules, the sklearn budget
regressor and its category-keyword relevance gating, the citation/confidence
structure — is ported verbatim (same prompts, same model `llama-3.3-70b-versatile`,
same clamping logic).

## Data flow

```
OpenStates ingestion (one-time + periodic refresh)
  → chunk state bill text at section boundaries
  → embed with sentence-transformers all-MiniLM-L6-v2 (local, free, 384-dim)
  → upsert to Pinecone index `billcheck-rk1s577`
  → also upsert a summary row into SQLite `ballot_measure` table (title, summary,
    category, state, jurisdiction, measure_id) for listing/filtering

GET /api/ballot/topics        → static topic list (housing, education, ...)
GET /api/ballot/measures      → SQLite query by zip→state + optional topic,
                                  falls back to SAMPLE_MEASURES only if the table
                                  is genuinely empty (never ingested)
POST /api/ballot/explain      → SQLite lookup for measure text/title
                                  → Pinecone retrieve_chunks (semantic search)
                                  → Groq rerank_chunks (relevance to this voter)
                                  → sklearn predict_budget_shifts
                                  → Groq generate_explanation (plain English + citations)
                                  → cached response
```

## Backend changes (merged into billcheck's existing structure)

**`app/schemas/`**
- `ballot_measure.py` — `Topic`, `Measure` (Pydantic, mirrors Candid's `measures.py`
  models) plus a new `BallotMeasure` `SQLModel` table (id, title, full_text, category,
  state, jurisdiction, source_url, ingested_at) — the SQLite system of record described
  above.
- `ballot_explain.py` — `Citation`, `BudgetShift`, `ExplainResponse` (Pydantic, ported
  from Candid's `models.py`). No `MapPin` — map pins are out of scope this phase.
- `ballot_explain.py` also defines `VoterContext`, a small Pydantic model with the
  four extra fields Candid's RAG prompts need that billcheck's `UserProfile` doesn't
  have: `housing_status` (renter/owner/other), `has_children` (bool). Rather than
  bloating billcheck's onboarding wizard schema, `/explain` accepts these as optional
  request fields (defaulting to `"other"` / `false`) alongside the existing
  `income_range`/`topic_interests` it already collects — avoids a breaking schema
  migration on `UserProfile` while still letting the personalization logic work.

**`app/services/`**
- `ballot_rag_retrieve.py` — Pinecone client + `retrieve_chunks()`, ported from
  `rag/retrieve.py`, using `PINECONE_API_KEY`/`PINECONE_HOST` from `Settings`.
- `ballot_rag_rerank.py` — `rerank_chunks()`, ported verbatim from `rag/rerank.py`,
  reusing billcheck's existing Groq client pattern (`llm_provider_utils.py`) instead
  of instantiating a new `Groq()` client inline.
- `ballot_rag_generate.py` — `generate_explanation()`, ported verbatim from
  `rag/generate.py` (same system prompt, same JSON-fence stripping).
- `ballot_budget_predict.py` — `predict_budget_shifts()`, `CATEGORY_BUDGETS_BY_STATE`,
  `CATEGORY_KEYWORDS`, ported verbatim from `ml/predict.py` + `ml/features.py`.
  `models/budget_regressor.pkl` copied into billcheck's backend as-is.
- `ballot_ingest_openstates.py` — ported from `scraper/openstates.py` +
  `scraper/ingest_states.py`, adapted to billcheck's `Settings`
  (`openstates_api_key`, `openstates_api_base_url` already exist in `config.py`) and
  to write into the new `ballot_measure` SQLite table + Pinecone upsert instead of
  ChromaDB.
- `ballot_cache.py` — billcheck has no Redis. Ported `cache.py`'s interface
  (`get_cache`/`set_cache` with TTL) but backed by a simple in-process dict with
  timestamp-based expiry, matching the "degrade gracefully" behavior of the original
  (cache miss just means recompute, never an error).

**`app/api/`**
- `ballot.py` — new router: `GET /api/ballot/topics`, `GET /api/ballot/measures`,
  `POST /api/ballot/explain`. Registered in `main.py` alongside the four existing
  routers.

## Frontend changes

**Foundation (prerequisite for this phase, since Candid's components use Tailwind +
shadcn/ui and billcheck currently has neither):**
- Install `tailwindcss` + config in the Vite app.
- Port the 5 shadcn primitives Candid actually uses: `button.tsx`, `card.tsx`,
  `badge.tsx`, `progress.tsx`, `sheet.tsx` (from `frontend/components/ui/`).
- Port Candid's font pairing (Syne + Newsreader) and category color tokens into a
  new stylesheet scoped to the Ballot Measures tab, so it doesn't fight billcheck's
  existing `App.css`/`index.css` on other tabs.

**New tab: "Ballot Measures"**
- `src/components/BallotMeasuresPage.tsx` — list view, ported from Candid's
  `app/ballot/page.tsx` + `MeasureCard.tsx`, calling `GET /api/ballot/measures`.
- `src/components/BallotMeasureDetail.tsx` — detail view, ported from Candid's
  `app/ballot/[measureId]/page.tsx`, combining `ExplanationPanel.tsx`,
  `CitationDrawer.tsx`/`CitationSection.tsx`, and `BudgetChart.tsx`, calling
  `POST /api/ballot/explain`.
- Added to `NAV_ITEMS` in `App.tsx` as a new tab, code-split with `lazy()` the same
  way `MapsPage` already is (it pulls in Recharts for `BudgetChart`, worth
  deferring from the initial bundle).
- New hook `src/hooks/useBallotMeasures.ts` / `useBallotExplain.ts`, following the
  fetch-wrapper pattern already used for facilities/districts rather than introducing
  SWR (Candid used SWR; billcheck doesn't currently depend on it — plain fetch +
  `useState`/`useEffect` matches existing hooks and avoids a new dependency for one
  feature).

## Error handling

- `/explain`: if Groq generation fails, return the same graceful fallback text
  Candid uses ("We couldn't generate an AI explanation right now...") rather than a
  500 — ported verbatim, this is good behavior.
- `/measures`: empty SQLite table → `SAMPLE_MEASURES` fallback (ported verbatim,
  clearly labeled in code as sample data, same as Candid).
- Ingestion script failures (OpenStates rate limits, embedding errors) logged and
  skipped per-bill, not fatal to the whole ingestion run — matches Candid's
  `run_max_ingest.py` pattern.

## Testing

- Unit tests for `ballot_rag_rerank`/`ballot_rag_generate` mocking the Groq client,
  asserting the JSON-fence-stripping and fallback-on-error paths.
- Unit tests for `ballot_budget_predict` asserting the clamp range and
  keyword-relevance gating (a measure with zero housing keywords should not produce
  a housing budget shift).
- Integration test for `GET /api/ballot/measures` against a seeded SQLite table
  (zip → state resolution, topic filter, sample-data fallback when empty).
- Manual verification of `POST /api/ballot/explain` end-to-end against the real
  Pinecone index once ingestion has run.

## Open item

Ingestion is a one-time backfill script the user needs to run locally (it costs
OpenStates API calls and Pinecone writes) — not something that runs automatically on
every backend start. Plan will include exact run instructions.
