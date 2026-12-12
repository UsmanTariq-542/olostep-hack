# 10 Run orchestration

**Owners:** Backend dev (orchestrator, API) and Frontend dev (progress screen).
**Depends on:** 05 to 08 (they can start as stubs returning fixtures).

## Backend tasks
1. State machine with allowed transitions (queued to running to completed|failed|insufficient_data). Pure, test first.
2. `runs/orchestrator.py`: the pipeline in `docs/TDD.md` section 3, with injected collectors and LLM clients, per-Competitor status updates written to `run_progress`, bounded concurrency (3).
3. Launch as an asyncio background task from `POST /businesses/{id}/runs`; on app start, mark leftover `running` Runs as `failed`.
4. `GET /runs/{id}`, `GET /businesses/{id}/runs`.
5. Tests: happy path with fixtures, one failing Competitor, insufficient data, unexpected exception.

## Frontend tasks
1. Progress screen polling `GET /runs/{id}` every 2 s: one row per Competitor with status, a clear overall state, auto-navigate to the Brief on completion, readable message on `insufficient_data` or `failed`.

## Files
`src/rivalbite/runs/**`, `src/rivalbite/api/runs.py`, `frontend/src/pages/Run*`

## Done when
Scenarios pass; stub-backed Run works end to end before real data is wired (this is the 22:00 checkpoint).
