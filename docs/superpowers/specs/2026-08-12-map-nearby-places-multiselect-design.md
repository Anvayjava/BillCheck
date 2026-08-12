# Map: Multiple Nearby Places + Multi-Select Category Filter

**Date:** 2026-08-12
**Status:** Approved
**Scope:** `frontend/src/components/CityMap.tsx`, `frontend/src/components/MapsPage.tsx`, `frontend/src/types/mapPin.ts`

## Problem

The Map page's category switcher (Education, Housing, Transportation, Public
Safety, Environment, Healthcare, Economy) currently has two limitations:

1. **One place per category.** `fetchCategoryPinOverpass` resolves only the
   single best-scored POI per category, so clicking a category always shows
   exactly one pin — never a set of nearby places to choose from.
2. **Exclusive (single-select) toggle.** `activeCategory` is a single value.
   Clicking a category deselects whatever was previously active. Categories
   that do resolve a place (e.g. Public Safety, Environment) can't be viewed
   together.

Reference: Candid's original implementation (`CityMap.tsx.bak`, pre-dating
the version that was ported into this repo) used a `Set<string>` of active
categories with independent, non-exclusive toggling and no camera movement
on filter change — this spec restores that interaction model while adding
multiple places per category, which neither Candid version had.

## Design

### 1. Multiple places per category (data layer)

`fetchCategoryPinOverpass(category, lat, lng): Promise<PinLocation | null>`
becomes `fetchCategoryPinsOverpass(category, lat, lng): Promise<PinLocation[]>`.

- Keeps the existing tiered priority queries (`PRIORITY_QUERIES`) and the
  "skip tier if it produced zero valid candidates" rule.
- Instead of taking only the top-scored candidate from the first non-empty
  tier, it takes **all valid candidates** from that tier, sorted by the
  existing `scoreCandidate` score (descending), capped at 10.
- Falls back to `fetchCategoryPinsMapboxFallback` (renamed from
  `fetchCategoryPinMapboxFallback`) only when every Overpass tier is empty —
  same trigger condition as today. The fallback collects matches across all
  its search terms (not just the first match), deduped by name+coordinates,
  capped at 10.
- `fetchAllPinsForArea`'s return type changes from
  `Record<string, PinLocation | null>` to `Record<string, PinLocation[]>`
  (empty array = nothing found for that category). The in-memory/localStorage
  cache follows the same shape change; `PIN_CACHE_VERSION` is bumped so old
  single-pin cache entries are discarded automatically.
- `MapPin` (`types/mapPin.ts`) gains an `id: string` field
  (`` `${category}:${lat.toFixed(6)},${lon.toFixed(6)}` ``), since multiple
  places in one category now share a `measure_id` and can no longer be
  distinguished by it alone.
- `resolvedPins` stays a flat `MapPin[]` (now up to 10 per category instead
  of 1) — existing consumers that filter by `.category` are unaffected.

### 2. Multi-select category filter (interaction layer)

`activeCategory: string | null` becomes `activeCategories: Set<string>`.

- Clicking a category's switcher button toggles its membership in the set —
  it does not affect any other category's membership.
- Marker visibility: a pin is shown if `activeCategories.size === 0` (no
  filter → show everything) or `activeCategories.has(pin.category)`.
- Switcher button `data-active` reflects `activeCategories.has(cat)`, so
  multiple buttons can render active simultaneously.
- **No camera movement on toggle.** Clicking a category button only updates
  visibility — no `flyTo`/`fitBounds`. The only camera animation is the
  existing one-time `flyTo` on initial load (ZIP center → first resolved
  pin), which is unchanged.
- Toggling a category off removes only its own pins from view. It does not
  touch `selectedPin`/the open `MapInfoCard` — the card only closes via its
  own close button, backdrop tap, or by clicking a different pin. This keeps
  toggle behavior purely visual, with no side effects on the info card.

### 3. Marker click → info card (interaction layer)

Unchanged from the already-approved direction: clicking any place marker
calls `onPinClickRef.current(pin)`, which opens the bottom `MapInfoCard` —
no separate map popup. This was already how direct marker clicks behaved in
Candid's code (the small narrative popup only ever fired from the
now-removed auto-fly-to-one-landmark path).

### 4. Removed (dead code)

The small `mapboxgl.Popup` narrative bubble, `IMPACT_NARRATIVES`, and
`getImpactNarrative` are deleted — their only caller was the
auto-fly-to-one-landmark flow this spec replaces. `getImpactLevel` is kept
(still used for pill impact styling).

### 5. `MapsPage.tsx`

Passes `selectedPinId={selectedPin?.id ?? null}` instead of
`selectedMeasureId`, so the "selected" pill highlight in `CityMap`'s
Effect D-extra tracks the specific place clicked rather than its category's
shared `measure_id`.

## Out of scope

- Fixing categories that resolve **zero** places for a given ZIP (an OSM
  data-coverage issue, not a selection-logic issue). Taking more candidates
  per tier does not change whether a tier has any candidates at all.
- A "select all" / "clear all" convenience control — not requested; each
  category toggles independently, matching Candid's original UI.
- Backend changes — pins remain fully client-side resolved
  (`backend/routers/map.py` equivalent, `backend/app/api/ballot.py`'s
  `SAMPLE_MEASURES`, are untouched).

## Testing

No frontend test infrastructure exists in this repo today (no test runner
configured in `frontend/package.json`). Verification will be manual, in the
browser: confirm multiple categories can be active at once, confirm each
shows multiple pins where available, confirm marker click opens the info
card, confirm toggling off a category removes only its pins.
