# 01 Frontend shell

**Owner:** Frontend dev (Codex). **Depends on:** specs/contracts.md only.

## Goal
Vite + React + TypeScript app with routing, auth guard, typed API client and a mock mode, so the whole UI can be built before the backend exists.

## Tasks (test first where it applies)
1. Scaffold `frontend/` (Vite, React, TypeScript, a CSS approach of your choice). Keep dependencies few.
2. Types for every model in `src/rivalbite/models.py` (hand-written or generated from `/openapi.json`).
3. API client module: base URL from env, attaches Bearer token, maps 401 to logout.
4. Routing and guard: `/login`, `/signup`, `/setup`, `/competitors`, `/run/:id`, `/brief/:id`.
5. Mock mode (`VITE_MOCK=1`): MSW or a tiny mock server returning contract-shaped data built from `tests/fixtures/`.
6. Layout: header with product name, logout, simple consistent styling.

## Files
`frontend/**`

## Done when
Scenarios in `feature.feature` pass (component or manual), and `npm run dev` with mock mode shows all routes.
