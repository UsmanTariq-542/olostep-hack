# 03 Business setup

**Owners:** Backend dev (data, API, extraction) and Frontend dev (setup and Basket confirm screens).
**Depends on:** 02 auth, 05 data collection (Olostep client) for extraction.

## Backend tasks
1. Static data: `src/rivalbite/data/service_areas.py` (about 8 Lahore areas with neighbours: Johar Town, Gulberg, DHA, Model Town, Faisal Town, Wapda Town, Iqbal Town, Cantt) and `basket.py` (about 8 Basket Items, see PRD 6.5). Test: neighbour ids all exist and relations are symmetric.
2. `POST/GET /businesses`, `GET /service-areas`, `GET /basket`.
3. `POST /businesses/{id}/own-menu/extract`: Foodpanda URL path reuses 05 collection and 06 matching; website path uses Olostep Map to find a menu URL, then extract. Returns best-effort prices.
4. `GET/PUT /businesses/{id}/basket-prices` with validation (positive integers).
5. Test with fixtures: Eastern Oven menu yields at least some Basket prices.

## Frontend tasks
1. Setup form: name, website, Foodpanda URL, Service Area dropdown.
2. Basket confirm screen: table of 8 items with extracted price (editable), a badge for the source, a clear marker for missing values; Save button.

## Files
`src/rivalbite/data/**`, `src/rivalbite/api/setup.py`, `frontend/src/pages/Setup*`, `Basket*`

## Done when
An Owner can create a Business and save a full set of Basket prices; Run start is refused until prices are complete.
