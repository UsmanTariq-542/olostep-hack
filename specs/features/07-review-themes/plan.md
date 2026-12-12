# 07 Review Themes

**Owner:** Backend dev. **Depends on:** 05 collection (reviews), Groq client from 06.

## Tasks
1. Prompt: give indexed reviews, ask for JSON themes with label, list of review indices (counts derive from indices, not from the LLM's own number).
2. Code builds `ReviewTheme` from indices: count = number of distinct indices; quotes = review text at those indices (verbatim, max 2 per theme).
3. Drop themes with count below 2; cap at 5 themes per restaurant.
4. Tests: index-to-quote logic with recorded LLM output; reviews from fixtures; fewer than 5 reviews returns empty; invalid indices ignored.

## Files
`src/rivalbite/analyze/themes.py`, `tests/test_themes.py`

## Done when
Scenarios pass; themes for Eastern Oven and a rival read sensibly when inspected by hand.
