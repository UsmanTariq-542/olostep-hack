# 08 Action Brief

**Owners:** Backend dev (analysis, candidates, phrasing, validator) and Frontend dev (Brief screen).
**Depends on:** 05, 06, 07, models.

## Backend tasks (tests first)
1. `analyze/prices.py`: per Basket Item, rival median and Owner gap; flags where Owner is above/below by a threshold (for example 8%). Pure.
2. `analyze/deals.py`: Deals rivals run that the Owner lacks (by type: BOGO, combo, percent off). Pure.
3. `brief/candidates.py`: build candidate Actions as structured facts (kind, numbers, evidence) and rank them (score = size of gap x number of rivals affected); confidence from sample size, effort by kind. Pure.
4. `brief/phrase.py`: Groq turns facts into `title` and `why` (JSON). Prompt forbids new numbers, names, claims.
5. `brief/validate.py`: extract numbers, URLs and restaurant names from the phrased text and require each to appear in the facts; reject otherwise; retry once; fallback templates. Pure and heavily tested.
6. Assemble `ActionBrief` with `unavailable` and `prose_available`.
7. `GET /runs/{id}/brief`.

## Frontend tasks
1. Brief screen: Change Log section on top (if present), Actions as cards (title, why, confidence and effort chips), expandable evidence with links and quotes, "data unavailable" notice for failed rivals, Re-run button.

## Files
`src/rivalbite/analyze/**`, `src/rivalbite/brief/**`, `tests/test_brief*.py`, `frontend/src/pages/Brief*`

## Done when
Scenarios pass on fixtures; a human reads the Brief for Eastern Oven versus 3 rivals and every number matches the source pages.
