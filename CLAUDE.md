# BillCheck — AI Agent & Developer Guide (CLAUDE.md)

## 1. Project Overview & Mission
**BillCheck** (incorporating features from the **Candid** civic platform) is an open-source, nonpartisan civic guide designed to demystify complex federal and state legislation, ballot measures, candidate spending, and local civic data for everyday citizens.

Key user-facing features:
- **Personalized Impact Breakdown**: Translates legislative text into plain-English summaries and estimated dollar/financial impact based on a user's housing, income, commute, and family profile.
- **State & Federal Ballot Measures**: Semantic search and RAG-driven explanations of state ballot measures citing actual section text.
- **Local Representatives**: Lookup of House/Senate representatives by ZIP code with party, district, contact, and social links.
- **Follow the Money**: Visual municipal/state budget allocation breakdowns by category compared against candidate platforms.
- **City Amenities & Community Map**: Interactive map showing local civic infrastructure (hospitals, clinics, transit, schools) within 5km using OpenStreetMap/Overpass.
- **Impact Simulator**: Interactive tool showing household budget shifts against simulated policy proposals.

---

## 2. Architecture & Tech Stack

### Frontend
- **Framework**: React 19 + TypeScript + Vite 8
- **Styling**: Tailwind CSS v3, custom styles (`App.css`, `ballot.css`), Syne + Newsreader + Oswald fonts
- **UI Components**: Radix UI primitives (`@radix-ui/react-dialog`, `@radix-ui/react-progress`, `@radix-ui/react-slot`), Lucide React icons
- **Data & Animation**: Framer Motion 13 (code-split), Recharts 3 (code-split), SWR 2, Mapbox GL / MapLibre (code-split)
- **Linter**: Oxlint (`oxlint`)
- **Hosting**: Netlify (`netlify.toml` configured with SPA fallback redirects to `/index.html`)

### Backend
- **Framework**: Python 3.11+ with FastAPI 0.115, Uvicorn, Pydantic v2, Pydantic Settings
- **ORM / Database**: SQLModel 0.0.22 / SQLAlchemy with SQLite (`legis.db` with WAL mode & busy timeout) or PostgreSQL/Supabase via `DATABASE_URL`
- **AI & RAG**:
  - **LLM**: Groq API (`llama-3.3-70b-versatile` via `AsyncOpenAI` client) for bill summarization, impact estimation, RAG reranking, and explanation generation
  - **Vector DB**: Pinecone (serverless index, 384 dimensions, cosine distance)
  - **Embeddings**: Sentence-Transformers (`all-MiniLM-L6-v2`, local inference)
- **ML Models**: Scikit-Learn Ridge regression model (`app/ml_models/budget_regressor.pkl` + `budget_historical.csv`) for state & personal budget shift prediction
- **Testing**: Pytest 8, pytest-asyncio, respx

### External APIs & Data Sources
- **Congress.gov v3 API**: Federal bills, sponsors, actions, and official URLs
- **OpenStates v3 API**: State-level bills and ballot measures
- **US Census Geocoder & Gazetteer**: Resolves 5-digit ZIPs to lat/lon centroids and US Congressional Districts
- **OpenStreetMap Overpass API**: Live query of hospitals, clinics, transit, and public amenities within 5km radius (no key required, cached in DB)
- **Civic Data**: In-repo UnitedStates/congress-legislators datasets (`legislators-current.json`, `legislators-social-media.json`)

---

## 3. Directory Structure

```
BillCheck/
├── dev.sh                     # Starts both backend (port 8000) and frontend (port 5173) concurrently
├── netlify.toml               # Netlify SPA deploy configuration
├── docs/                      # Architecture plans and specs
│   └── superpowers/
│       ├── plans/             # Step-by-step implementation plans
│       └── specs/             # Feature specifications (e.g. ballot RAG, map places)
├── backend/
│   ├── requirements.txt       # Python dependencies
│   ├── pytest.ini             # Pytest configuration
│   ├── .env.example           # Example backend configuration
│   ├── app/
│   │   ├── main.py            # FastAPI entry point, CORS, lifespan, router registrations
│   │   ├── core/
│   │   │   ├── config.py      # Pydantic Settings & environment variables
│   │   │   └── database.py    # Engine initialization, SQLite WAL pragmas, schema backfills
│   │   ├── schemas/           # SQLModel & Pydantic models
│   │   │   ├── bill.py, bill_summary.py
│   │   │   ├── ballot_measure.py, ballot_explain.py
│   │   │   ├── user_profile.py, impact_estimate.py
│   │   │   ├── race.py, follow_money.py
│   │   │   ├── district.py, facility.py, zip_centroid.py
│   │   ├── api/               # FastAPI endpoints
│   │   │   ├── bills.py       # Federal bills list, stats, topics, summary, impact, sync
│   │   │   ├── ballot.py      # /topics, /measures, /explain (RAG pipeline)
│   │   │   ├── user_profiles.py # CRUD for user personalization profile
│   │   │   ├── districts.py   # ZIP to congressional district resolution
│   │   │   ├── facilities.py  # Nearby facilities via Overpass
│   │   │   ├── races.py       # Candidate races and platform details
│   │   │   ├── follow_money.py # Municipal/state budget allocations
│   │   │   └── representatives.py # Representatives by ZIP
│   │   ├── services/          # Core business logic, API clients & RAG
│   │   │   ├── ballot_budget_predict.py   # Ridge regression budget shift predictor
│   │   │   ├── ballot_cache.py            # In-process TTL cache for explain queries
│   │   │   ├── ballot_openstates_ingest.py# Ingestion script: OpenStates -> Pinecone + SQLite
│   │   │   ├── ballot_rag_retrieve.py     # Pinecone semantic query
│   │   │   ├── ballot_rag_rerank.py       # Groq-based relevance reranking
│   │   │   ├── ballot_rag_generate.py     # Groq-based plain-English explanation synthesis
│   │   │   ├── bill_fetch.py, bill_text.py, bill_sync.py
│   │   │   ├── bill_summarizer.py, impact_estimator.py
│   │   │   ├── congress_client.py, census_client.py
│   │   │   ├── district_lookup.py, facility_lookup.py, civic_legislators.py
│   │   │   └── zip_centroid_sync.py
│   │   ├── ml_models/
│   │   │   ├── budget_regressor.pkl       # 16-feature Ridge regression model
│   │   │   └── budget_historical.csv      # Historical state budget data (2015-2023)
│   │   └── data/
│   │       ├── legislators-current.json
│   │       └── legislators-social-media.json
│   └── tests/                 # Comprehensive unit & integration tests
└── frontend/
    ├── package.json           # Dependencies and scripts (vite, react, etc.)
    ├── vite.config.ts
    ├── tailwind.config.js
    └── src/
        ├── App.tsx            # Main shell with tab router and code-split lazy routes
        ├── components/
        │   ├── NavHeader.tsx          # Top navigation bar
        │   ├── LandingPage.tsx        # Hero & onboarding entry point
        │   ├── ProfileForm.tsx        # User profile builder (housing, income, commute, etc.)
        │   ├── BallotPage.tsx         # Measures list with topic filters and ZIP comparison
        │   ├── MeasurePage.tsx        # Single measure detailed RAG breakdown
        │   ├── RepresentativesPage.tsx# Congress members lookup
        │   ├── RacesPage.tsx          # Candidate races & comparison
        │   ├── MapsPage.tsx           # Mapbox GL nearby facility view
        │   ├── ImpactSimulator.tsx    # Policy budget adjustment simulator
        │   └── LiveDemo.tsx, CityMap.tsx, CompareExplanationCard.tsx, etc.
        ├── hooks/             # Custom SWR and async data hooks
        ├── lib/               # Utility functions and shared helpers
        ├── types/             # TypeScript type definitions
        └── api/               # API clients matching backend endpoints
```

---

## 4. Environment Variables & Setup

### Backend `.env` (`backend/.env`)
| Variable | Description |
|---|---|
| `CONGRESS_API_KEY` | Congress.gov API v3 key (for federal bill syncing) |
| `OPENSTATES_API_KEY` | OpenStates / Plural API key (for state legislation ingestion) |
| `GROQ_API_KEY` | Groq API key for Llama 3.3 70B inference |
| `PINECONE_API_KEY` | Pinecone vector DB key |
| `PINECONE_HOST` | Pinecone host URL (e.g. `https://billcheck-xxx.svc.xxx.pinecone.io`) |
| `DATABASE_URL` | Defaults to `sqlite:///./legis.db` (or PostgreSQL/Supabase URI) |

---

## 5. Development & Testing Commands

### Start Everything Together
```bash
./dev.sh
```
Runs backend on `http://localhost:8000` and frontend on `http://localhost:5173`.

### Backend Commands
```bash
cd backend
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start FastAPI server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Run tests
pytest

# Ingest ballot measures from OpenStates
python -m app.services.ballot_openstates_ingest --state CA --max-bills 50
```

### Frontend Commands
```bash
cd frontend

# Install dependencies
npm install

# Start Vite dev server
npm run dev

# Lint code
npm run lint

# Typecheck and build for production
npm run build
```

---

## 6. Critical Implementation Details & Rules

### 1. Pinecone vs. SQLite Separation
- **SQLite / DB** is the system of record for **metadata and listing/filtering** (`BallotMeasure` table). Pinecone does not support metadata filtering without a vector or standard table browsing.
- **Pinecone** is strictly used for **semantic vector retrieval** (`retrieve_chunks`) inside `/api/ballot/explain`.
- Never attempt ChromaDB-style `.get(where=...)` on the Pinecone client.

### 2. ML Budget Regressor (16 Features)
- `app/ml_models/budget_regressor.pkl` is a scikit-learn Ridge model that requires **exactly 16 features**:
  `cat_*`, `jur_*`, `reg_*`, `year_norm`, `lag_1`, `rolling_3yr`, `budget_log`.
- Features are populated using `app/ml_models/budget_historical.csv`. Do not alter the feature dimensions.

### 3. Nonpartisan & Grounding Constraints for LLM Prompts
- Summaries and explanations generated by Groq must:
  - Be strictly nonpartisan; **NEVER** recommend how a citizen should vote.
  - Rely exclusively on provided legislative text (cite actual sections / `chunk_id`).
  - Keep summaries concise (1–3 sentences).
  - Return clean JSON without markdown code fences or conversational fluff.

### 4. Database Concurrency & Migrations
- SQLite runs in **WAL (Write-Ahead Logging)** mode with `busy_timeout=10000` to prevent database locking errors during concurrent reads and background syncs.
- Schema changes are managed in `app/core/database.py` via `_ADDED_COLUMNS` and migration functions (like `_migrate_legacy_userprofile_table`), which work against both SQLite and Supabase/Postgres.

### 5. Frontend Code Splitting
- Heavy libraries (`mapbox-gl`, `framer-motion`, `recharts`, `swr`) are lazy-loaded via `React.lazy()` and `Suspense` inside `App.tsx` to maintain fast initial page load times.
