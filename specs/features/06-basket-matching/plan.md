# 06 Basket matching

**Owner:** Backend dev. **Depends on:** 05 collection, models, Groq client.

## Tasks
1. `match/rules.py`: deterministic matcher using keywords and sizes (zinger, fries, wings, drinks, "small/medium/large", inches). Pure, unit tested first.
2. `llm/groq.py`: small client (JSON mode, retries with backoff, rate-limit handling); injectable.
3. `match/llm_match.py`: batch the unmatched items per restaurant into one prompt: list of Basket Items plus items; response is JSON `{item_index: basket_item_id | null}`; validate ids against the Basket; unknown ids become null.
4. Cache LLM results per (restaurant, item name, size) in the Snapshot data to save tokens.
5. Tests: rules on fixture menus; LLM path with a recorded response; invalid ids ignored.

## Files
`src/rivalbite/match/**`, `src/rivalbite/llm/groq.py`, `tests/test_match*.py`

## Done when
Eastern Oven and Delish menus produce plausible matches and all scenarios pass; the model name is checked against Groq's current docs and set in `GROQ_MODEL`.
