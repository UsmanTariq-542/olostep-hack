# 11 Fixtures mode and demo data

**Owner:** Backend dev. **Depends on:** 05, 10.

## Tasks
1. `olostep/fixtures_client.py`: same interface as the real client, answers from `tests/fixtures/` by URL. Missing fixture returns a controlled failure.
2. Config flag `FIXTURES_MODE`; `/health` exposes it.
3. `scripts/seed_demo.py`: demo Owner, Eastern Oven Business (Johar Town), confirmed Basket prices from its fixture.
4. Fixtures are real captures and extraction varies between calls (Caprinos' menu gave 73, 56, 10, 8 and 0 items on different attempts). Keep the good captures; tests for empty or tiny results build those responses in test code, never by editing a fixture. See `tests/fixtures/README.md`.
5. Keep `tests/fixtures/` free of secrets and unedited.

## Files
`src/rivalbite/olostep/fixtures_client.py`, `scripts/seed_demo.py`, `tests/fixtures/**`

## Done when
Full UI flow runs with the network off.
