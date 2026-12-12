# RivalBite

RivalBite helps independent Lahore fast-food Owners compare nearby restaurants' prices, Deals, and reviews. A Run turns those comparisons into an Action Brief with links and original review quotes. Re-running adds a Change Log based on the previous completed Run.

## Run the demo offline

Install Node.js 20.19+ or 22.12+. From the repository root in PowerShell:

```powershell
cd frontend
npm ci
$env:VITE_MOCK = '1'
npm run dev
```

After the first dependency install, the fixture preview works without internet access, API keys, PostgreSQL, or a Python server. Open [localhost:5173](http://localhost:5173), log in with `preview@example.com` / `preview123`, and choose **Use example**. Review the Eastern Oven Basket, discover Competitors, and select **Start Run**. Open the evidence in the Brief, then select **Run again**. The preview reuses the same captures, so the second Run reports no changes.

On macOS or Linux, run `VITE_MOCK=1 npm run dev` in place of the last two PowerShell lines.

Eastern Oven is an example using captured public menu and review data. Use sample credentials. Preview data is kept in browser storage, and opening the original Foodpanda evidence pages requires internet access.

![RivalBite Action Brief with matched prices and Foodpanda evidence](docs/assets/action-brief.png)

[Watch the captioned fixture demo](docs/assets/rivalbite-fixture-demo.webm) or read the [demo script](docs/demo-script.md).

## Run with the live backend

You need Python with [uv](https://docs.astral.sh/uv/), a local PostgreSQL database, and the frontend dependencies.

```powershell
copy .env.example .env      # then fill in OLOSTEP_API_KEY, GROQ_API_KEY, DATABASE_URL, JWT_SECRET
uv sync
uv run python -m rivalbite.db.migrate
uv run python -m rivalbite.seed                       # demo Owner, Eastern Oven and one finished offline Run
uv run uvicorn rivalbite.api.main:app --reload        # terminal 1, http://localhost:8000
cd frontend; npm ci; copy .env.example .env.local; npm run dev   # terminal 2, http://localhost:5173
```

Log in with `demo@rivalbite.local` / `rivalbite-demo`. Set `FIXTURES_MODE=1` in `.env` to run the whole product offline from the saved captures (no Olostep credits, no Groq). With `FIXTURES_MODE=0` a Run on three Competitors takes about 2 minutes for new pages and under a minute when Snapshots are cached. Run `uv run pytest` for the tests; `uv run pytest -m live -s` also runs the live Olostep and Groq checks.

## Configuration

| Setting | Purpose |
| --- | --- |
| `VITE_MOCK`, `VITE_API_URL` | Frontend: `1` for the browser fixture preview (default `0`); FastAPI base URL (default `http://localhost:8000`). |
| `DATABASE_URL`, `JWT_SECRET` | Local PostgreSQL connection and JWT signing key. |
| `OLOSTEP_API_KEY` | Live collection. Never sent to the browser. |
| `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_MATCH_MODEL` | Groq: Action wording and Review Themes (default `openai/gpt-oss-120b`), and Basket matching (default `openai/gpt-oss-20b`). |
| `FIXTURES_MODE`, `AUTH_DISABLED_DEMO` | Offline mode from `tests/fixtures`; skip login as the seeded demo Owner. |
| `SNAPSHOT_MAX_AGE_HOURS`, `DEFAULT_COMPETITORS`, `MAX_COMPETITORS` | Snapshot cache age (6), Competitors suggested (4) and allowed (5). |

Keep backend secrets in the root `.env` (gitignored), frontend settings in `frontend/.env.local`.

## How RivalBite uses Olostep

Olostep is the only data source: there are no HTML parsers or hand-written scrapers. Every Competitor, price, Deal and review in an Action Brief comes from an Olostep response.

| Olostep call | Where it is used | What we learned |
| --- | --- | --- |
| Search, `POST /v1/searches` | **Competitor discovery.** Searches `foodpanda.pk` for fast-food restaurants in the Owner's Service Area and its neighbouring areas, then ranks and de-duplicates restaurant pages (`src/rivalbite/collect/discovery.py`). | For Johar Town it returned real nearby restaurants (Dough Joe, NY 212, Fire Cheeza and others), excluding the Owner's own page. |
| Scrape with `llm_extract`, `POST /v1/scrapes` | **Menu and Deals.** One call per restaurant page with a JSON schema for items, sizes, prices, Deals and rating (`src/rivalbite/olostep/schemas.py`). Also used on the Owner's own Foodpanda page to pre-fill Basket prices. | Costs 10 credits per page. Extraction is not deterministic: the same Caprinos page returned 73, 56, 10, 8 and 0 items on different attempts, so every result is validated (at least 5 items) and retried up to 3 times. |
| Scrape on the restaurant's `/reviews` page | **Review evidence.** Original review text and dates; we quote reviews verbatim and link back to the page (`src/rivalbite/collect/snapshot.py`). | Returned about 30 reviews per restaurant. Star ratings per review are usually missing, so Themes are built from complaint text only. |
| Map, `POST /v1/maps`, then Scrape | **Owner website fallback.** Finds the menu page on the Owner's own site before scraping it (`src/rivalbite/api/setup.py`). | Brand homepages often have no prices: in early testing only 1 of 3 returned a usable menu, so Foodpanda is the primary source. |
| `GET /user/credits/info` | **Run cost.** Free call; a Run's cost is the credit balance before minus after. | A Run on 3 Competitors costs roughly 60 to 100 credits, and nothing for pages served from the Snapshot cache. |

Design choices that follow from this:

- **Snapshot cache.** Collected pages are stored in PostgreSQL and reused for `SNAPSHOT_MAX_AGE_HOURS` (6), so repeated demos and Re-runs spend no credits.
- **Parallel and resilient.** Menu and reviews are scraped in parallel and Competitors three at a time. One failed Competitor is reported as unavailable; a Run needs at least two usable Competitors. Bad-key and out-of-credit responses are not retried, and the API key never appears in errors.
- **Numbers from code, words from the LLM.** Price gaps, Deal gaps and ranking are computed in Python. Groq only phrases each Action, and a grounding check rejects any sentence with a number, URL or restaurant name that is not in the facts. Every Action carries Olostep evidence (a Foodpanda link or a review quote).
- **Real captures as tests.** [tests/fixtures](tests/fixtures/README.md) holds real Olostep responses for Eastern Oven, Caprinos, Delish Pizza Bar, Papa Johns and the area search. The same captures power `FIXTURES_MODE=1` and the browser preview.

See the [PRD](docs/PRD.md) and [technical design](docs/TDD.md) for the full architecture.

## Development

Run `npm run build` from `frontend/` to type-check and build. The pure Python modules use the shared Pydantic models and can be checked with Python 3.13 and Pydantic 2 installed:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests
```

Open a PR to `main` for review. See [LICENSE](LICENSE) for licensing.
