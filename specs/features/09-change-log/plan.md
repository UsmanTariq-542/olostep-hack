# 09 Change Log

**Owners:** Frontend dev (diff engine, pure Python, after the shell exists) and Backend dev (wiring) and Frontend dev (UI section).
**Depends on:** 05 (Snapshots), 08 (Brief).

## Tasks
1. `diff/engine.py`: `diff_snapshots(prev: Snapshot, curr: Snapshot) -> list[ChangeItem]` comparing Basket-matched prices, Deals (normalised text), rating. Write tests first with small hand-made Snapshots plus two fixture variants.
2. Backend: find the previous completed Run for the Business, load matching Snapshots, call diff, attach to Brief. Skip competitors missing on either side.
3. Frontend: Change Log panel at the top of the Brief; empty state "No changes since <date>".
4. Demo plan: take the first real Run Saturday ~22:00 and a second one Sunday ~06:00; show whatever genuinely changed, or say so.

## Files
`src/rivalbite/diff/**`, `tests/test_diff.py`, `frontend/src/components/ChangeLog*`

## Done when
Scenarios pass; nothing in the diff code can create a change that is not in the data.
