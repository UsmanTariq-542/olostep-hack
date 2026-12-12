# Specs

Spec-driven workflow: **PRD** (`docs/PRD.md`) then **TDD** (`docs/TDD.md`, technical design) then **feature files and plans** (here) then tests then code.

- `contracts.md`: API contract between backend and frontend.
- `features/NN-name/feature.feature`: Gherkin scenarios (acceptance criteria).
- `features/NN-name/plan.md`: owner, dependencies, tasks (test-first), files, done condition.

**BE** = Backend dev (Claude Code user). **FE** = Frontend dev (teammate, Codex).

| # | Feature | BE | FE | Notes |
|---|---|---|---|---|
| 01 | Frontend shell | | Everything | Needs only `contracts.md`; start here |
| 02 | Auth | API, hashing, JWT, isolation | Login/sign-up screen | Cut line Sat 20:00 |
| 03 | Business setup | Data, API, own-menu extraction | Setup + Basket confirm screens | |
| 04 | Competitor discovery | Search, ranking, API | Competitor Set screen | |
| 05 | Data collection | Olostep client, extraction, cache | **Price parser** (pure Python, after shell) | |
| 06 | Basket matching | Everything | | Groq client lives here |
| 07 | Review Themes | Everything | | |
| 08 | Action Brief | Analysis, phrasing, validator | Brief screen | Core of the product |
| 09 | Change Log | Wiring into Brief | **Diff engine** (pure Python) + UI panel | Cut first if time is short |
| 10 | Run orchestration | Orchestrator, API | Progress screen | 22:00 end-to-end checkpoint |
| 11 | Fixtures and demo mode | Everything | | Safety net for the demo |
| 12 | Submission assets | Olostep usage section | README, video, post, repo hygiene | Due Sun 10:00 |

## Start order
- **FE starts now:** 01 (mock mode from `tests/fixtures`), then screens for 02, 03, 04, 10, 08.
- **BE starts now:** DB migration 0001, 02 auth, 05 Olostep client, then 06 to 08, then 10.
- **FE picks up pure modules** (05 price parser, 09 diff engine) once the shell and one screen exist.

## Rules
1. Change `models.py` or `contracts.md` only in a small PR both approve; announce it in the chat.
2. Behaviour changes: edit the `.feature` and `plan.md` first.
3. Branches `<name>/<feature>`, for example `usman/05-collection`; PR to `main`; the other dev glances and merges.
4. Run the tests for your area before opening a PR.

## Checkpoints (Sat 12 Dec)
13:10 to 15:00 docs and contracts; 15:00 to 22:00 parallel build; **22:00** first end-to-end with stubs and the first real Run; Sun 04:00 polish; Sun 06:00 second Run and record; **Sun 10:00 submit**.
