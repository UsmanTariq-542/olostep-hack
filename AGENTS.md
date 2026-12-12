# AGENTS.md

RivalBite: competitor intelligence for Lahore fast-food owners (Olostep hackathon, deadline Sun 2026-12-13 10:00). Read `docs/PRD.md`, `docs/TDD.md`, `specs/README.md` and `GLOSSARY.md` first.

## Rules
- Work from the feature's `plan.md`; write the test first for pure modules.
- Use the glossary's terms (Owner, Competitor Set, Basket, Snapshot, Run, Action Brief). Do not use the words in `_Avoid_`.
- Numbers in the Action Brief come from code, never from the LLM. Every Action needs evidence.
- Never edit `tests/fixtures/*` (real Olostep captures). Never commit `.env` or any key.
- Do not change `src/rivalbite/models.py` or `specs/contracts.md` without both developers agreeing.
- Do not install dependencies or add services without saying so in the PR.
- Use sync `psycopg` (with `asyncio.to_thread` in async code). Never `AsyncConnection`: it fails on Windows' default event loop.
- Every route that touches a Business or Run must check the Owner owns it (`load_business`, `_owned_run`).

## Stack
Python 3.13 (uv), FastAPI, PostgreSQL 16 (local, SQL migrations in `db/migrations/`), React + Vite + TypeScript, Olostep API, Groq API.

## Commands (once set up)
`uv sync`, `uv run pytest`, `uv run uvicorn rivalbite.api.main:app --reload`, `cd frontend && npm run dev`. Use `FIXTURES_MODE=1` to run without Olostep.
