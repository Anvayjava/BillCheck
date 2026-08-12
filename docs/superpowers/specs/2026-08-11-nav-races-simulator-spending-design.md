# Phase B: NavHeader + Races + Simulate + Spending — Design Spec

Date: 2026-08-11
Status: proposed
Source: continuation of the Candid → billcheck port. Phase A (UserProfile schema
migration) is done. This phase adds three new tabs (Races, Simulate, Spending) and
restyles the nav bar using Candid's real `NavHeader.tsx`.

## Goal

Add "Races," "Simulate," and "Spending" to the nav bar, backed by real ported
Candid pages: `races/page.tsx`, `ImpactSimulator.tsx`, `BudgetVisualizer.tsx`. Restyle
the header using Candid's `NavHeader.tsx`. Everything copied as literally as
possible from the real source (not the aspirational `CANDID.md`), adapted only
where Next.js/Vite or routing/localStorage mechanics force a change.

## Key payoff from Phase A

Candid's components expect a profile shaped like `{ zip_code, housing_status,
has_children, household_income_bracket, ... }` (from `lib/types.ts`'s
`UserProfile`). Because Phase A already migrated billcheck's `UserProfile` to
this exact field set, the only adapter needed is a hook that fetches billcheck's
*real* backend-persisted profile (via `getStoredProfileId()` + `fetchProfile()`)
instead of Candid's `localStorage`-only `useUserProfile()` — the shape underneath
now matches exactly, no field translation needed.

## Adaptations required (mechanical, not judgment calls)

1. **`useUserProfile()`**: Candid's version is a pure `localStorage` wrapper
   (key `candid_user_profile`). Replaced with a billcheck-specific
   `useCandidProfile()` hook that reads `getStoredProfileId()` (already in
   `api/userProfile.ts`) and fetches the real profile — same return shape
   (`{ profile }`), same consumers work unchanged.
2. **`NavHeader.tsx`**: Next.js (`Link`, `useRouter`, `usePathname`) → billcheck's
   `App.tsx` uses tab-state, not client routing. Ported as a new `NavHeader.tsx`
   taking `activeTab`/`onNavigate` props instead of `href`/`pathname`, keeping the
   exact Tailwind classes, ZIP badge dropdown, and mobile hamburger menu.
3. **Races zip→state resolution**: Candid's `civic.py` imports a static
   `data/zip_coords.py` table. Per the established convention from the Ballot
   Measures phase (reuse billcheck's real Census-backed
   `district_lookup.get_district_for_zip`), the ported `civic.py` takes `state`
   as a parameter instead of resolving it internally — the API router resolves
   ZIP→state via the real district lookup before calling it.
4. **`ImpactSimulator.tsx`**: fetches `/api/races` directly (not through
   `useRaces`) — same endpoint this phase adds for the Races page. Its
   `next/font/google` Syne/Newsreader loading is dropped since those fonts are
   already loaded via `<link>` in `index.html` (added during the Ballot Measures
   phase) — replaced with the same `var(--font-syne)`/`var(--font-newsreader)`
   custom properties the component already uses internally, just defined in CSS
   instead of via the Next.js font loader.
5. **New dependency**: `framer-motion` (races page, BudgetVisualizer, ImpactSimulator
   all use it for animation) and `swr` (the hooks use it). Both added as real
   dependencies — full literal port this time, not a plain-fetch reinterpretation
   like the Ballot Measures phase, since the user asked for maximum fidelity.

## What is NOT touched this phase

- Representatives page upgrade (sharing the new civic.py-derived data) — a
  natural follow-on since this phase builds the shared legislator service, but
  not requested this turn. Flagged for a quick follow-up.
- Landing page reskin — not requested this turn.
- Map (still on hold, no Mapbox token).

## Backend: new legislator data service (shared foundation for Races)

**Data files to copy** (static, real `unitedstates/congress-legislators` dataset):
`backend/data/legislators-current.json` (1.4MB), `backend/data/legislators-social-media.json`
(146KB) → copied into billcheck's `backend/app/data/`.

**`app/services/civic_legislators.py`** — ported from Candid's `services/civic.py`,
verbatim except: `zip_to_state` import removed, `get_legislators_for_zip` becomes
`get_legislators_for_state(state: str)`; `_budget_stance()` (hash-jittered party
template) and `_PARTY_STANCES`/`_PARTY_PRIORITIES` kept exactly as-is per the
user's explicit instruction to port Candid's data as given, fabricated or not.
Same Wikipedia bio enrichment (`ThreadPoolExecutor`, 2s timeout).

**`app/api/races.py`** — new router: `GET /api/races?zip=`, `GET
/api/races/{race_id}?zip=`, resolving ZIP→state via `get_district_for_zip` then
calling `build_races_for_state`. Same `Source`/`Candidate`/`Race` Pydantic
models as Candid's `routers/races.py`.

**`app/services/follow_money.py`** + **`app/api/follow_money.py`** — ported
verbatim from Candid's `routers/follow_money.py`: `BUDGETS_BY_STATE`,
`CANDIDATE_PLANS_BY_STATE` (fictional candidate names, per user's explicit "port
as-is" instruction), `GET /api/follow-the-money?zip=`. ZIP→state resolution via
`get_district_for_zip`, same as the Races router.

## Frontend

**New files, ported close to verbatim** (Tailwind classes, inline styles, and
component structure kept exactly as Candid's source, only import paths and data
sources adapted):
- `src/hooks/useCandidRaces.ts` (was `useRaces.ts`) — SWR hook, same shape
- `src/hooks/useFollowMoney.ts` — SWR hook, same shape
- `src/hooks/useCandidProfile.ts` (was `useUserProfile.ts`) — adapted per point 1 above
- `src/lib/candidTypes.ts` (was `lib/types.ts`) — `CATEGORY_COLORS`, `Race`,
  `Candidate`, `FollowMoneyResponse`, `Topic` types
- `src/lib/budgetData.ts` (was `lib/budget-data.ts`) + `src/lib/budgetByState.json`
  (was `budget-by-state.json`) — static real Census-derived per-state budget data
- `src/components/NavHeader.tsx` — ported per point 2 above
- `src/components/RacesPage.tsx` (was `app/races/page.tsx`) — all sub-components
  (`StanceDonut`, `ComparisonChart`, `CandidateCard`, `RaceSection`, etc.) in one
  file, matching Candid's single-file structure
- `src/components/BudgetVisualizer.tsx` — ported verbatim including the
  fictional `CANDIDATES`/`RIPPLE` data
- `src/components/ImpactSimulator.tsx` — ported per point 4 above

**`App.tsx`**: `Tab` type gains `"races" | "simulate" | "spending"`. `NAV_ITEMS`
gains three entries. Header markup replaced with `<NavHeader>` (still driven by
`tab`/`setTab`, not routing). All three new tabs lazy-loaded like the existing
`MapsPage`/`BallotMeasuresPage` pattern, since `framer-motion` + `recharts` +
`swr` are non-trivial bundle weight to defer from the initial load.

## Testing

Backend: unit tests for `civic_legislators.get_legislators_for_state` (party
mapping, chamber inference, deterministic `_budget_stance` hashing) and
`build_races_for_state` (Senate grouping, House per-district grouping, district
sort order) using a small fixture legislators list rather than the full 1.4MB
real dataset. Integration test for `/api/races` and `/api/follow-the-money`
routers.

Frontend: no new test framework, matching the established convention — these
components get the same "no formal test, verified via `tsc -b` + manual browser
check" treatment as the Ballot Measures frontend work.
