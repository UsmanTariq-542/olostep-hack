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

## Frontend and backend configuration

| Setting | Purpose |
| --- | --- |
| `VITE_MOCK` | Set to `1` for the browser fixture preview. Defaults to `0`. |
| `VITE_API_URL` | FastAPI base URL. Defaults to `http://localhost:8000`. |
| `DATABASE_URL`, `JWT_SECRET` | Local PostgreSQL connection and JWT signing settings for the backend. |
| `OLOSTEP_API_KEY`, `GROQ_API_KEY`, `GROQ_MODEL` | Server-side settings for live collection and generation. |
| `FIXTURES_MODE`, `AUTH_DISABLED_DEMO` | Backend fixture and seeded-Owner switches. |
| `SNAPSHOT_MAX_AGE_HOURS`, `DEFAULT_COMPETITORS`, `MAX_COMPETITORS` | Backend collection and discovery settings. |

Copy `frontend/.env.example` to `frontend/.env.local` for frontend settings. Keep backend secrets in the root `.env`, using `.env.example` as a template. The browser preview is runnable on this branch. The live FastAPI pipeline, PostgreSQL migrations, and backend fixture seeding are tracked separately.

## How RivalBite uses Olostep

| Olostep call | Purpose | Capture results |
| --- | --- | --- |
| Search, `POST /v1/searches` | Find Foodpanda restaurant pages using a cuisine and Service Area query. | The Johar Town pizza search returned restaurant pages used for fixture discovery. |
| Scrape, `POST /v1/scrapes` with `llm_extract` | Extract menu items, prices, Deals, ratings, and review counts. | Early validation returned 19–73 items on three menus in 12–27 seconds per page. Later attempts included empty extractions. |
| Scrape on a Foodpanda `/reviews` page | Extract original review text and dates for evidence. | One validation pass returned 30 reviews. Individual star ratings were absent. |
| Map, `POST /v1/maps`, followed by Scrape | Locate a Business menu or ordering page when a website is supplied. | Direct homepage extraction returned prices for one of three brands in early testing, which motivated looking for the menu page first. |

The offline preview reads the saved captures in [tests/fixtures](tests/fixtures/README.md). Its Runs make no Olostep calls. See the [PRD](docs/PRD.md) and [technical design](docs/TDD.md) for the live architecture.

## Development

Run `npm run build` from `frontend/` to type-check and build. The pure Python modules use the shared Pydantic models and can be checked with Python 3.13 and Pydantic 2 installed:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests
```

Open a PR to `main` for review. See [LICENSE](LICENSE) for licensing.
