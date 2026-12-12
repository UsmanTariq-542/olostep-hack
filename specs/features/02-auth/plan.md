# 02 Auth

**Owners:** Backend dev (API, hashing, JWT, isolation) and Frontend dev (login and sign-up screen).
**Depends on:** DB migration 0001 (owners table). **Cut line:** working by Sat 20:00, else use the demo fallback.

## Backend tasks (tests first)
1. Test: hash and verify password with argon2; test: JWT encode/decode and expiry.
2. `src/rivalbite/auth/` (hashing, tokens), dependency `current_owner`.
3. `POST /auth/signup`, `POST /auth/login`, `GET /me`.
4. Test: isolation, Owner B gets 404 on Owner A's resources (add per resource as routes land).
5. Demo flag `AUTH_DISABLED_DEMO` and a seed script creating a demo Owner.

## Frontend tasks
1. One screen with a login/sign-up toggle, inline error messages (wrong password, email taken).
2. Store token (localStorage), logout button, redirect after login to `/setup` (or the last Brief if a Business exists).

## Files
`src/rivalbite/auth/**`, `src/rivalbite/api/auth.py`, `tests/test_auth*.py`, `frontend/src/pages/Auth*`

## Done when
All scenarios pass; a second account cannot see the first account's data.
