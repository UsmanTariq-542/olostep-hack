# 03 Business setup

**Owners:** Backend dev (data, API, extraction) and Frontend dev (setup and Basket confirm screens).
**Depends on:** 02 auth, 05 data collection (Olostep client) for extraction.

## Backend tasks
1. Static data: `src/rivalbite/data/service_areas.py` (about 8 Lahore areas with neighbours: Johar Town, Gulberg, DHA, Model Town, Faisal Town, Wapda Town, Iqbal Town, Cantt) and `basket.py` (include common Lahore fast-food items across pizza, burgers, pasta, wraps, sides, drinks, desserts and Deals). Test: neighbour ids all exist and relations are symmetric.
2. `POST/GET /businesses`, `GET /service-areas`, `GET /basket`.
3. `POST /businesses/{id}/own-menu/extract`: Foodpanda URL path reuses 05 collection and 06 matching; website path uses Olostep Map to find a menu URL, then extract. Returns best-effort prices.
4. `GET/PUT /businesses/{id}/basket-prices` with replacement semantics. Accept partial or empty submissions and validate entered prices as positive integers.
5. Test with fixtures: Eastern Oven menu yields at least some Basket prices.

## Frontend tasks
1. Setup form: name, website, Foodpanda URL, Service Area dropdown.
2. Basket confirm screen: render the full API catalog with optional editable prices and a source badge for entered prices. Allow the Owner to save with any or all prices blank.

## Files
`src/rivalbite/data/**`, `src/rivalbite/api/setup.py`, `frontend/src/pages/Setup*`, `Basket*`

## Done when
An Owner can create a Business and save the prices that apply. A valid Competitor Set can start a Run even when the confirmed Basket is empty.
