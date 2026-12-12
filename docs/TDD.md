# RivalBite: Technical Design Document

Companion to `docs/PRD.md`. The PRD says what we build; this says how. API shapes are in `specs/contracts.md`; feature scenarios and task plans are in `specs/features/`. Terms follow `GLOSSARY.md`.

## 1. Architecture

```
React (Vite)  --HTTPS-less localhost-->  FastAPI  --> PostgreSQL 16 (local)
 (frontend dev)                            |  \--> Olostep API  (search, scrape, map)
                                           |   \-> Groq API     (mapping, themes, phrasing)
                                           \--> background Run worker (asyncio task)
```

- One repo, three areas: `src/rivalbite/` (backend), `frontend/` (React), `db/migrations/` (SQL).
- Backend and frontend only talk through the API in `specs/contracts.md`.
- A Run is an asynchronous job: `POST /runs` returns immediately; a background task does the work and updates status rows; the frontend polls `GET /runs/{id}`.

## 2. Repository layout

```
docs/PRD.md  docs/TDD.md            product and technical docs
specs/README.md                      feature index, owners, order
specs/contracts.md                   API contract
specs/features/NN-name/feature.feature   Gherkin scenarios (acceptance)
specs/features/NN-name/plan.md           tasks, owner, files, test list
src/rivalbite/
  models.py        Pydantic contracts (shared)
  config.py        env settings
  api/             FastAPI routers (auth, setup, competitors, runs)
  auth/            hashing + JWT
  olostep/         thin HTTP client + schemas for extraction
  collect/         discovery, snapshot collection, cache
  parse/           price parser (pure)
  match/           basket matching (Groq) + rules
  analyze/         price gaps, deal gaps (pure), review themes (Groq)
  brief/           action assembly, LLM phrasing, grounding validator
  diff/            change log (pure)
  runs/            orchestrator, status updates
  db/              connection, repositories
tests/             unit + integration; tests/fixtures/ = real Olostep responses
frontend/          Vite + React + TypeScript
db/migrations/     0001_init.sql, ...
```

## 3. Run pipeline

1. **Load** Business, basket prices, Competitor Set (included only).
2. **Collect** per Competitor (parallel, limit 3 at a time): get Snapshot from cache if younger than `SNAPSHOT_MAX_AGE_HOURS` (6); otherwise scrape menu page and `/reviews` page through Olostep with `llm_extract`. Update progress per Competitor. Retry an empty extraction up to 2 times.
3. **Own side:** build the Business Snapshot from Owner-confirmed basket prices (and Foodpanda page if present).
4. **Gate:** fewer than 2 Competitors with data gives `insufficient_data` and stops.
5. **Match:** map each menu item to a Basket Item (Groq, batched per restaurant; deterministic rules first for obvious names/sizes).
6. **Analyze (pure Python):** price gap per Basket Item vs median of matched rivals; Deals the Owner lacks; rating gaps. **Themes (Groq):** group each restaurant's reviews into English themes with counts and verbatim quotes.
7. **Candidate Actions:** code creates structured candidate facts (kind, numbers, evidence URLs/quotes), ranks them by simple scoring.
8. **Phrase:** Groq turns each candidate's facts into `title` and `why`. Validator rejects any output containing a number, URL or restaurant name not present in the candidate's facts; on reject, retry once, then fall back to a templated sentence.
9. **Change Log:** if a previous completed Run exists, diff Snapshots.
10. **Store** the Brief and mark the Run `completed`.

## 4. Key design decisions

| Decision | Reason |
|---|---|
| Numbers computed in code, LLM only phrases | Prevents hallucinated figures; owners will check them |
| Grounding validator on LLM output | Cheap, testable guard; keeps "evidence-backed" claim true |
| `llm_extract` through Olostep for pages | Verified working on Foodpanda; no HTML parsers to maintain |
| Extraction retried and validated | Output is not deterministic: during fixture capture, Caprinos' menu returned 73 items once and 0 on another try, and Papa Johns returned 0 items. Treat empty or tiny results as failures and retry |
| Also store the page markdown | Lets a fallback parser or a later re-extraction work without scraping again |
| Shared snapshot cache keyed by Foodpanda URL | Saves credits; two Owners with the same rival share a scrape |
| Own auth (argon2 + JWT) | No external service; local-only demo; simple to test |
| Local Postgres, plain SQL migrations | Agreed; no Docker needed on the teammate PC |
| Service-area adjacency as a static file | No geocoding in 24 hours |
| Fixtures mode | Demo and tests survive network or Foodpanda failure |

## 5. Data model (DDL sketch, authoritative version in `db/migrations/`)

```sql
owners(id serial pk, email text unique not null, password_hash text not null, created_at timestamptz default now());
businesses(id serial pk, owner_id int references owners, name text not null, website text, foodpanda_url text,
           service_area_id text not null, created_at timestamptz default now());
basket_prices(business_id int references businesses, basket_item_id text, price_pkr int, is_minimum bool default false,
              source text not null, primary key (business_id, basket_item_id));
competitors(id serial pk, business_id int references businesses, name text, foodpanda_url text not null,
            included bool default true, similarity_reason text, unique (business_id, foodpanda_url));
runs(id serial pk, business_id int references businesses, status text not null, message text,
     credits_used int, started_at timestamptz default now(), finished_at timestamptz);
run_progress(run_id int references runs, competitor_name text, status text, error text, primary key (run_id, competitor_name));
snapshots(id serial pk, source_url text not null, fetched_at timestamptz not null, data jsonb not null,
          markdown text);                                  -- shared cache, index on (source_url, fetched_at desc)
run_snapshots(run_id int references runs, snapshot_id int references snapshots, role text, primary key (run_id, snapshot_id));
action_briefs(run_id int primary key references runs, generated_at timestamptz, brief jsonb not null);
```

`basket` and `service_areas` are static data in code (`src/rivalbite/data/`), not tables.

## 6. Auth

- `POST /auth/signup|login` accepts email and password; passwords hashed with argon2; JWT (HS256, `JWT_SECRET`, 24 h expiry) returned.
- A FastAPI dependency decodes the JWT on every protected route and yields `owner_id`.
- Every repository query that touches Owner data takes `owner_id` and filters by it. A test must prove Owner A cannot read Owner B's Business, Run or Brief.
- Cut line: if auth is not working by Sat 20:00, seed one demo owner and make the dependency return it (flag `AUTH_DISABLED_DEMO=1`).

## 7. Configuration (`.env`, never committed)

`OLOSTEP_API_KEY`, `GROQ_API_KEY`, `DATABASE_URL`, `JWT_SECRET`, `FIXTURES_MODE` (0/1), `SNAPSHOT_MAX_AGE_HOURS` (default 6), `GROQ_MODEL`, `MAX_COMPETITORS` (5), `DEFAULT_COMPETITORS` (4). `.env.example` lists the names.

## 8. Olostep usage

| Call | Where | Notes |
|---|---|---|
| `POST /v1/searches` | discovery | query per Service Area; `include_domains: ["foodpanda.pk"]` |
| `POST /v1/scrapes` + `llm_extract` | menu and reviews | JSON schema in `src/rivalbite/olostep/schemas.py`; ask for `json` and `markdown` |
| `POST /v1/maps` then scrape | Owner website | find a menu or order URL, then extract |
| Credits | | a 3-menu, 1-review test cost about 80 credits; estimate about 25 per Competitor |

The client is a thin `httpx` wrapper (the Python SDK targets Python 3.11 to 3.13; HTTP keeps us independent of that). It records credits used per Run.

## 9. Testing strategy (test-first where it pays)

- **Pure modules, strict TDD:** price parser, diff engine, price-gap and deal-gap analysis, grounding validator, area map, status transitions.
- **Mocked integration:** Olostep and Groq clients are injected; tests use `tests/fixtures/*.json` (real captured responses) and recorded Groq outputs.
- **API tests:** FastAPI `TestClient` against a test database; auth isolation test is mandatory.
- **One live smoke test** (`pytest -m live`, off by default): one real competitor end-to-end.
- **Frontend:** component tests for the Brief and Change Log with fixture data; one manual end-to-end pass before recording.
- **Fixtures:** `tests/fixtures/` holds real responses for Eastern Oven (test Business), Caprinos, Delish Pizza Bar, Papa Johns and one search. Some are partial because extraction was flaky; the tests must cover empty extractions on purpose.

## 10. Error handling

| Case | Behaviour |
|---|---|
| Scrape fails or returns empty after retries | Competitor `failed`, listed under `unavailable` |
| Fewer than 2 Competitors with data | Run `insufficient_data`, no Brief |
| Groq rate limit | Exponential backoff, then facts-only Brief with `prose_available=false` |
| Validator rejects phrasing twice | Templated sentence from the facts |
| Duplicate/invalid Foodpanda URL on add | 422 with message |
| DB or auth failure | Standard 5xx/401; never leak internals |

## 11. Security and privacy

JWT secret and API keys only in `.env`; `.env` is gitignored. Passwords never logged. Only Foodpanda public pages are scraped. Reviews are stored only as short quotes and counts for evidence. Respect the demo's honesty: the stand-in Business (Eastern Oven) is named as an example only.

## 12. Setup (README must cover)

1. Install PostgreSQL 16 (Windows installer or `winget install PostgreSQL.PostgreSQL.16`), create database `rivalbite`.
2. `uv sync`, copy `.env.example` to `.env`, fill keys, set `DATABASE_URL`.
3. `uv run python -m rivalbite.db.migrate` applies `db/migrations/*.sql`.
4. `uv run uvicorn rivalbite.api.main:app --reload` and `cd frontend && npm install && npm run dev`.
5. `FIXTURES_MODE=1` to run without Olostep.

## 13. Workflow

- Spec first: change `feature.feature` and `plan.md` before code when behaviour changes.
- Branches `<owner>/<feature>`; PR to `main`; the other developer reviews briefly.
- `src/rivalbite/models.py` and `specs/contracts.md` change only with both developers' agreement, in their own small PR.
- Both AI tools read `AGENTS.md` (Claude Code via `CLAUDE.md`).

## 14. Risks specific to the design

- **Flaky extraction** (observed): mitigated by retries, markdown fallback, fixtures mode, shared cache, and recording early.
- **Foodpanda blocking** under repeated scraping: cap Competitors, cache, throttle to 3 parallel.
- **Basket matching quality:** small Basket, show matches to Owner on the confirm screen.
- **Time:** auth and Change Log are the first things to cut after the 22:00 integration checkpoint.
