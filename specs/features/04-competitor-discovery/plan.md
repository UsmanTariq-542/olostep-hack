# 04 Competitor discovery

**Owners:** Backend dev (search, ranking, API) and Frontend dev (Competitor Set screen).
**Depends on:** 03 business setup, Olostep client from 05.

## Backend tasks
1. Query builder: areas = Business area + neighbours; query like "pizza restaurants in {area} Lahore", `include_domains=["foodpanda.pk"]`, limit 10. Test with `tests/fixtures/search.johar-town-pizza.json`.
2. Filter to restaurant URLs (`/restaurant/<id>/<slug>`), drop the Business's own URL, drop duplicates and branches of the same chain in the same area (keep one).
3. Rank by similarity: cuisine match, rating closeness, price tier when Basket prices exist. Keep reasons in `similarity_reason`. Pure function, unit tested.
4. Endpoints: `POST .../competitors/discover`, `GET/PUT .../competitors`. Validate Foodpanda URL pattern; max 5 included.
5. Fetch the restaurant name for pasted URLs (from the URL slug first, from the page if needed).

## Frontend tasks
1. List of proposed Competitors with name, rating, reason, remove toggle; field to paste a Foodpanda URL; Continue button (disabled if fewer than 2 included).
2. Fixture preview: suggest five restaurants when available and let the Owner add or edit a Competitor without Foodpanda by entering known Basket prices. Keep manual entries in the fixture store until the live API supports them.

## Files
`src/rivalbite/collect/discovery.py`, `src/rivalbite/api/competitors.py`, `frontend/src/pages/Competitors*`

## Done when
Scenarios pass; discovery for Johar Town using the saved search fixture returns a sensible 4.
