# 05 Data collection

**Owners:** Backend dev (Olostep client, extraction, retries, cache, storage). **Frontend dev takes the price parser** once the frontend shell exists (about hour 4 to 5): pure module, ideal test-first work.
**Depends on:** models, DB migration 0001.

## Backend tasks
1. `olostep/client.py`: `httpx` wrapper (search, scrape, map), bearer auth from env, timeouts, error mapping, credits tracking. Injectable for tests.
2. `olostep/schemas.py`: JSON schemas for menu and reviews extraction (see fixture requests in `tests/fixtures/*.json`).
3. `collect/snapshot.py`: collect a restaurant: scrape menu and reviews; ask for `json` and `markdown`; validate non-empty (at least 5 menu items or 1 Deal); retry up to 2; build `Snapshot`.
4. `collect/cache.py`: shared cache by source URL with max age from config.
5. Tests with fixtures: Eastern Oven and Delish menus parse; an empty response triggers retry; stale vs fresh cache.

## Frontend dev task (pure module, Python)
`src/rivalbite/parse/prices.py`: `parse_price(raw) -> (int|None, is_minimum)` covering the examples table in `feature.feature` and the real strings in the fixtures (`Rs. 600`, `1,212`, `From Rs. 649`, deal text like `Rs. 1,450 (was Rs. 2,900)`). Also `parse_deal(text) -> Deal`. Write tests first from fixture strings.

## Files
`src/rivalbite/olostep/**`, `src/rivalbite/collect/**`, `src/rivalbite/parse/prices.py`, `tests/test_parse_prices.py`, `tests/test_collect*.py`

## Done when
All scenarios pass against fixtures; one live smoke test collects one real restaurant.
