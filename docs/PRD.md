# RivalBite: Product Requirements Document

Status: draft v1 (2026-12-12). Terms follow `GLOSSARY.md`; capitalised terms are defined there.
Event: Olostep "Agents at Work" hackathon, Lahore. Submission closes Sun 2026-12-13 10:00.

## 1. Summary

RivalBite tells a Lahore fast-food **Owner** what to change this week. The Owner enters their brand and area. RivalBite finds nearby **Competitors** on its own, collects their menus, prices, **Deals** and customer reviews from Foodpanda using Olostep, and produces an **Action Brief**: 3 to 5 ranked **Actions**, each backed by evidence the Owner can click and verify. Running it again shows a **Change Log** of what rivals changed since the last **Run**.

## 2. Problem

An independent pizza or fast-food owner in Lahore competes with a dozen nearby outlets whose prices, Deals and reviews change weekly. Checking them means opening Foodpanda for each rival by hand, which is slow, so it is rarely done. Owners guess their prices, miss rivals' promotions, and never read the complaints that rivals' customers are writing.

## 3. Target user

- **Primary:** the Owner of 1 to 3 independent fast-food outlets in Lahore. They decide prices and promotions themselves.
- **Not targeted:** national chains (they have research teams), suppliers, non-food businesses.
- **Validation status:** no owner interviewed yet. Hackathon demo uses a real public Foodpanda restaurant as a stand-in and says so openly. Pitching to real owners is a post-hackathon step.

## 4. Goals and non-goals

### Goals
1. One end-to-end flow a business owner understands in under a minute.
2. Every claim in the Action Brief traces to a source link or a verbatim review quote.
3. Olostep does the real work: discovery, scraping, extraction (judged criterion).
4. Re-running shows genuine change over time (per-Owner history).
5. Demo is robust: works on cached fixtures if the network or Foodpanda fails.

### Non-goals
- Deployment to a public host (runs locally; demo is a recorded video).
- Google Maps, Instagram, Facebook, WhatsApp as data sources (Google Maps was tested and returns no usable content).
- Supplier research (the earlier SupplyIQ idea; supplier sites rarely publish prices).
- Revenue or profit estimates. Confidence and effort labels only.
- Verticals other than Lahore fast food. Cities other than Lahore.
- Google/OAuth login, password reset, email verification, roles, teams.
- Payments, notifications, scheduled automatic runs (stretch only).

## 5. User flow

1. **Sign up / log in** with email and password.
2. **Setup:** Owner enters the Business (brand name or website) and picks a Service Area from a preset Lahore list.
3. **Own menu:**
   - If the Business is on Foodpanda, it is found and scraped.
   - Otherwise, if the Owner gave a website, RivalBite finds its menu page and extracts prices.
   - The Owner can review extracted prices and enter any prices that apply. Every Basket Item is optional and an empty Basket can proceed to a Run.
4. **Competitor Set:** RivalBite proposes 4 Competitors (max 5) at a similar level in the Service Area. The Owner can remove any, or add one by pasting its Foodpanda URL.
5. **Run:** progress screen shows each Competitor as pending, scraping, done or failed.
6. **Action Brief:** 3 to 5 Actions with evidence tabs. If an earlier Run exists, a **Change Log** appears at the top.
7. **Re-run** repeats steps 5 to 6 with fresh data. Owner can log out and return later; history is kept.

## 6. Functional requirements

### 6.1 Auth
- FR-A1: Sign up and log in with email and password. Passwords stored hashed (argon2).
- FR-A2: API issues a JWT; every API route except sign-up/login verifies it.
- FR-A3: All Owner data (Business, Competitor Set, Runs, Briefs) is scoped to the authenticated Owner.
- FR-A4: No email verification, reset or OAuth.

### 6.2 Business and Service Area
- FR-B1: An Owner has one or more Businesses (UI exposes one is enough for the demo).
- FR-B2: Service Area is chosen from a static list of Lahore neighbourhoods. Each has a hand-written list of 2 to 3 neighbouring areas; Competitors are searched in the area and its neighbours. This approximates a 5-7 km radius; no geocoding.

### 6.3 Competitor discovery
- FR-C1: Discovery uses Olostep Search with queries like "pizza restaurants in <area> Lahore", restricted to Foodpanda restaurant pages.
- FR-C2: Candidates are filtered to the same cuisine type and ranked by similarity to the Business (price tier from Basket prices where known, rating, review count).
- FR-C3: Default Competitor Set size is 4, maximum 5. The Owner can remove entries and add entries by Foodpanda URL.
- FR-C4: A Business not on Foodpanda still gets a Competitor Set; its own prices come from its website or the confirm form.

### 6.4 Data collection (per Competitor and the Business)
- FR-D1: Menu page: Olostep scrape with `llm_extract` using a fixed JSON schema (restaurant, rating, review count, menu items with name, size, price, category, Deals).
- FR-D2: Reviews page (`/reviews` on Foodpanda): up to about 30 recent reviews with text and date. Star ratings are often missing and must not be relied on.
- FR-D3: Owner's own website (when used): Olostep Map to find the menu or order page, then scrape with `llm_extract`.
- FR-D4: Results are stored as a **Snapshot**, with source URL and fetch time.
- FR-D5: A shared Snapshot cache is keyed by Foodpanda URL; a Snapshot younger than a configurable age (default 6 hours) is reused instead of scraping again.
- FR-D6: Prices are parsed into integer PKR from formats such as `1,212`, `Rs. 600`, `From Rs. 649`. "From" prices are flagged as minimum prices.

### 6.5 Basket matching and comparison
- FR-M1: The **Basket** covers common Lahore fast food, including pizza, burgers, pasta, wraps, fried chicken, sides, drinks, desserts and Deals. Each Basket Item identifies a comparable type and size. Price comparisons use only confirmed Business prices with matching Competitor prices.
- FR-M2: An LLM (Groq) maps each menu item to at most one Basket Item, with size, or to none. Unmatched items are not price-compared.
- FR-M3: Price gaps, averages, medians and "how many rivals run a Deal Y does not" are computed in Python, never by the LLM.
- FR-M4: Review Themes: the LLM groups each Competitor's reviews into themes (for example late delivery, cold food, small portions, high price) with a count and verbatim quotes. Reviews may be English or Roman Urdu; themes and Actions are written in English; quotes stay in the original text.

### 6.6 Action Brief
- FR-ACT1: A Brief has 3 to 5 Actions ranked by importance.
- FR-ACT2: Each Action has: **title** (one line), **why** (1 to 2 sentences using only computed numbers), **evidence** (Foodpanda links and/or original review quotes), **confidence** (high / medium / low), **effort** (low / medium / high).
- FR-ACT3: Action categories: price gap vs rivals; rival Deal the Owner lacks; rival weakness the Owner can exploit (from Review Themes); Owner's own complaint themes to fix.
- FR-ACT4: The LLM receives only structured facts and may only phrase them. It must not introduce numbers, restaurants or claims absent from the facts. Output is validated: any number or URL not present in the input facts rejects the Action.
- FR-ACT5: An Action without evidence is dropped. No revenue or sales estimates.
- FR-ACT6: Briefs are stored with the Run.

### 6.7 Change Log
- FR-CL1: If the Owner has a previous Run, the new Brief starts with a Change Log comparing Snapshots: price changes on Basket Items, Deals added or removed, rating changes, new Review Themes.
- FR-CL2: If nothing changed, it says so. Data is never altered or fabricated to show a change.

### 6.8 Failure behaviour
- FR-F1: A Competitor whose scrape fails is skipped and listed in the Brief as "data unavailable" with the reason.
- FR-F2: If fewer than 2 Competitors yield data, no Brief is produced and the Owner is told why.
- FR-F3: If Groq is rate-limited, retry with backoff; if it still fails, show the computed facts table without prose.
- FR-F4: **Fixtures mode** (config flag) runs the whole flow from stored real responses without calling Olostep, for development and as a demo safety net.

## 7. Use of Olostep (judged criterion)

| Need | Olostep feature | Verified |
|---|---|---|
| Find Competitors in an area | Search (`/v1/searches`) | Yes, returned Foodpanda restaurant pages for Johar Town |
| Menu, prices, Deals, rating from a Foodpanda page | Scrape + `llm_extract` (`/v1/scrapes`) | Yes, 3 of 3 pages (19 to 73 items each, 12 to 27 s) |
| Reviews | Scrape + `llm_extract` on `/reviews` | Yes, 30 reviews on 1 page tested; star ratings came back empty |
| Owner's own website menu | Map, then Scrape + `llm_extract` | Partly: 1 of 3 brand homepages returned prices; others need the menu page |
| Google Maps reviews | Scrape | No: returned no usable content. Dropped |

The README must explain these calls, since the submission is judged on how well Olostep is used.

## 8. Architecture

- **Frontend:** React (Vite). Talks only to the backend API.
- **Backend:** FastAPI on Python 3.13 (pinned with `uv`; the Olostep SDK supports 3.11 to 3.13, so the pipeline may call the HTTP API directly if needed).
- **Database:** PostgreSQL 16, local on each developer's machine. Schema in versioned SQL files in the repo (`db/migrations/`). Each developer has their own database; the only shared artefacts are the migrations, fixtures and a seed script.
- **Auth:** own implementation in FastAPI (email + password, argon2, JWT). Cut line: if not working by Sat 20:00, fall back to a single seeded demo user.
- **LLM:** Groq free tier, used only for Basket mapping, Review Themes and phrasing Actions. Specific model chosen and rate limits checked before build.
- **Runs:** a Run is an asynchronous job; the frontend polls its status.
- **API contract:** FastAPI's generated OpenAPI spec, plus `specs/contracts.md` and Pydantic models, define the boundary so the frontend can be built against fixtures.
- **Secrets:** `.env` only (`OLOSTEP_API_KEY`, `GROQ_API_KEY`, `DATABASE_URL`, `JWT_SECRET`). Never committed.

### Data model (outline)
- `owners` (id, email, password_hash)
- `businesses` (owner_id, name, website, foodpanda_url, service_area)
- `competitor_sets` / `competitors` (business_id, foodpanda_url, name, included)
- `runs` (business_id, status, started_at, finished_at)
- `snapshots` (restaurant key, source_url, fetched_at, raw JSON, parsed menu items, deals, reviews); competitor Snapshots shared by URL, the Owner's own Snapshot tied to the Run
- `action_briefs` / `actions` (run_id, rank, title, why, evidence, confidence, effort)

Exact columns are defined in the migrations and contracts, not here.

## 9. Success criteria

For the demo and judges (70% project, 30% reach):
1. A new viewer can sign up, run RivalBite for a Johar Town pizza place and see a Brief in under a few minutes.
2. Every Action shows clickable evidence that matches the source.
3. The Brief contains at least one price-gap Action, one Deal Action and one review-based Action, from real data.
4. A second Run on another day shows a real Change Log (or states honestly that nothing changed).
5. The demo works from fixtures if live scraping fails.
6. Public GitHub repo with a README covering setup, Olostep usage, and how to run the demo; demo video posted on X and LinkedIn tagging @olostep.

## 10. Risks and open items

| Risk / open item | Mitigation |
|---|---|
| Foodpanda blocks or throttles scraping, or its terms restrict it | Cache Snapshots, small Competitor Sets, fixtures mode, record the video early |
| Same-item matching is wrong (naming and size differences) | Small fixed Basket, compare only matched items, show matches to the Owner |
| LLM invents facts | Facts computed in code; output validated against input facts; Actions without evidence dropped |
| Groq free-tier limits | Cache, retries with backoff, facts-only fallback |
| Postgres setup on a PC without Docker (teammate has no Docker Desktop) | Install PostgreSQL natively (Windows installer or `winget`); README documents setup and a one-command DB create-and-migrate script. Docker Compose is an optional extra for the machine that has Docker |
| Own-website extraction often fails on homepages | Map to find the menu page; Owner confirm screen and 8-item form as fallback |
| Auth integration eats the schedule | Cut line Sat 20:00, seeded demo user |
| No real owner validated the idea | Say so in the demo; pitch to owners after the hackathon |
| Open: final Basket list, neighbour-area map, Groq model name, Python 3.13 pin | Decide during contract writing and first build hours |

## 11. Work split and schedule

- **Backend (Claude Code user):** Olostep pipeline, Groq mapping and Brief, matching, FastAPI, Postgres, auth.
- **Frontend (teammate, Codex):** React screens (setup, Competitor Set, progress, Action Brief with Change Log), demo video, X/LinkedIn post, README. After the frontend skeleton exists: price parser and diff engine as pure, test-first modules.
- **Process:** spec-driven. PRD, then `specs/contracts.md` and Pydantic models, then tests against fixtures (mock Olostep and Groq, plus one live smoke test), then implementation. Short-lived feature branches merged through PRs to `main`.
- **Schedule (Sat 2026-12-12):** 13:10 to 15:00 PRD, contracts, fixtures, `AGENTS.md`; 15:00 to 22:00 parallel build; 22:00 first end-to-end and first real Run; to Sun 04:00 polish and error cases; Sun 06:00 second Run and record video; 09:00 README, post, submit; **10:00 deadline**.

## 12. Project facts

- Public GitHub repository (`olostep-hack`), MIT licence, `.env` never committed.
- Name: RivalBite (repository name stays `olostep-hack`).
