# Fixtures

Unedited responses from the Olostep API, captured 2026-12-12. Each file holds `{request, status, response}`.

| File | What | Notes |
|---|---|---|
| `eastern-oven.menu.json` / `.reviews.json` | Test Business | 33 menu items, 7 deals, 29 reviews |
| `caprinos.menu.json` / `.reviews.json` | Competitor | 56 items; 30 reviews |
| `delish-pizza-bar.menu.json` / `.reviews.json` | Competitor | 19 items, small menu; 30 reviews |
| `papa-johns.menu.json` / `.reviews.json` | Competitor | 78 items; 30 reviews |
| `search.johar-town-pizza.json` | Discovery | 10 Foodpanda links |

Read the extraction result with `json.loads(response["result"]["json_content"])`.

## Known behaviour
- `llm_extract` output **varies between calls**. For Caprinos' menu we saw 73, 56, 10, 8 and 0 items on different attempts, and Papa Johns once returned 0 menu items and 0 reviews. The product retries and validates; tests for empty or tiny results build them in code.
- Foodpanda review star ratings usually come back empty; text and date are reliable.
- Price strings vary: `1,212`, `Rs. 600`, `Rs 1,099`, `From Rs. 649`, deal text with `(was Rs. ...)`.

## Rules
- Do not edit these files. Re-capture instead, and keep the best result (a gate such as "at least 20 menu items" works).
- No secrets are stored; requests carry no API key.
