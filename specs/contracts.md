# API contracts

The boundary between backend (FastAPI) and frontend (React). Types live in `src/rivalbite/models.py`; FastAPI generates the OpenAPI spec from them at `/openapi.json`. If this file and the code disagree, fix the disagreement in a PR that both developers approve.

Base URL (local): `http://localhost:8000`. All routes except `/auth/*` and `/health` need `Authorization: Bearer <jwt>`. Errors use `{"detail": "<message>"}` with a normal HTTP status (400, 401, 403, 404, 409, 422).

## Auth
| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/auth/signup` | `Credentials` | `TokenResponse` (409 if email exists) |
| POST | `/auth/login` | `Credentials` | `TokenResponse` (401 if wrong) |
| GET | `/me` | | `{id, email}` |

## Reference data
| Method | Path | Returns |
|---|---|---|
| GET | `/service-areas` | `ServiceArea[]` |
| GET | `/basket` | `BasketItem[]` |
| GET | `/health` | `{status: "ok", fixtures_mode: bool}` |

## Business setup
| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/businesses` | `BusinessIn` | `Business` |
| GET | `/businesses` | | `Business[]` (only the caller's) |
| GET | `/businesses/{id}` | | `Business` |
| PUT | `/businesses/{id}` | `BusinessIn` | `Business`. Edits name, links and area (same validation as create). If `foodpanda_url` changes, prices not entered manually are dropped so the next Run re-reads them |
| POST | `/businesses/{id}/own-menu/extract` | | `BasketPrice[]` (best effort from Foodpanda page or website; unknown prices have `price_pkr: null`) |
| GET | `/businesses/{id}/basket-prices` | | `BasketPrice[]` |
| PUT | `/businesses/{id}/basket-prices` | `BasketPricesIn` | `BasketPrice[]`. Replaces the stored set. Partial or empty submissions are accepted; entered prices must be positive integers (422 otherwise). `source` may be `manual` |

## Competitors
| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/businesses/{id}/competitors/discover` | | `Competitor[]` (4 proposed, max 5) |
| GET | `/businesses/{id}/competitors` | | `Competitor[]` (current set) |
| PUT | `/businesses/{id}/competitors` | `CompetitorSetIn` | `Competitor[]` (max 5; validates each Foodpanda URL) |

## Runs
| Method | Path | Returns |
|---|---|---|
| POST | `/businesses/{id}/runs` | `RunOut` with `status: queued` (202). Basket prices are optional, so an empty Basket can run. 409 only if fewer than 2 included Competitors |
| GET | `/businesses/{id}/runs` | `RunOut[]`, newest first |
| GET | `/runs/{id}` | `RunOut` (poll every 2 s while `queued`/`running`) |
| GET | `/runs/{id}/brief` | `ActionBrief` (404 until `completed`; for `insufficient_data` returns 409 with `detail`) |

## Status values
- Run: `queued`, `running`, `completed`, `failed`, `insufficient_data`.
- Competitor progress: `pending`, `scraping`, `done`, `failed`.

## Rules the frontend can rely on
1. `ActionBrief.actions` has 1 to 5 items (usually 3 to 5; fewer when little is evidence-backed) sorted by `rank`; each has at least one `evidence` entry with a `url`.
2. `change_log` is `null` on the first Run. An empty `changes` list means "nothing changed" and must be shown as such.
3. `unavailable` lists Competitors that failed; show them, never hide them.
4. If `prose_available` is false, `why` still holds the computed facts as plain text.
5. Price gap Actions exist only for Basket Items where the Owner entered a price; with an empty Basket the Brief contains deal and review Actions only.
6. `price_pkr` is an integer in PKR. `is_minimum` means the source said "From Rs. X".
7. Quotes in `Evidence.text` are verbatim and may be in Roman Urdu; do not translate.
8. `Evidence.label` (optional) says whose evidence it is, e.g. `Review of Delish Pizza Bar (competitor)`, `Review of your restaurant`, `Menu of Papa Johns (competitor)`. Show it next to the evidence.
9. `ReviewTheme.sentiment` is `complaint` (default) or `praise`.
10. `ActionBrief.competitor_reports` (optional, default `[]`) has one `CompetitorReport` per collected Competitor: `name`, `source_url`, `rating`, `strengths` (what it does better than the Owner) and `opportunities` (its weaknesses the Owner can use). Each `CompetitorPoint` has `text` and `evidence`. Built from facts only (no LLM); both lists may be empty, show "No clear strength/weakness found".

## Mocking for the frontend
Until the backend is ready, serve responses built from `tests/fixtures/` with the same shapes (a small mock server or MSW handlers). Fixtures mode on the backend (`FIXTURES_MODE=1`) serves the same data through the real API.
