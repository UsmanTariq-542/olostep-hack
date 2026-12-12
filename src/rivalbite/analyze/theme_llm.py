"""Ask Groq to group a restaurant's reviews into complaint themes; code builds the evidence."""
from __future__ import annotations

import json
from collections.abc import Sequence

from rivalbite.analyze.themes import build_review_themes
from rivalbite.match.llm_match import JsonChat
from rivalbite.models import Review, ReviewTheme

MAX_REVIEWS = 30
MAX_CHARS = 220  # reviews are truncated in the prompt only; quotes keep the full original text

SYSTEM = (
    "You analyse customer reviews of a restaurant in Lahore. Reviews may be in English or Roman Urdu. "
    "Group the feedback into short English themes. COMPLAINTS are problems, for example from these labels when "
    "they fit: 'food quality', 'cold food', 'late delivery', 'slow service', 'rude staff', 'small portions', "
    "'high prices', 'wrong order', 'packaging', 'cleanliness', 'seating and ambience', 'missing items', "
    "'no offers or deals'. PRAISES are things customers like, for example: 'tasty food', 'fast delivery', "
    "'good portions', 'good value', 'friendly staff', 'fresh ingredients', 'good packaging'. "
    "Use a short label of your own only when none fit. "
    "Reply with a JSON object: {\"complaints\": [{\"label\": \"<english theme>\", \"review_indices\": [<index>, ...]}], "
    "\"praises\": [{\"label\": \"<english theme>\", \"review_indices\": [<index>, ...]}]}. "
    "List every review index that mentions the theme. Use only indices you were given. Do not invent themes."
)


async def generate_themes(
    groq: JsonChat, restaurant: str, source_url: str, reviews: Sequence[Review], *, model: str | None = None
) -> list[ReviewTheme]:
    """Complaint Review Themes for one restaurant. `source_url` is the reviews page the quotes come from."""
    sample = list(reviews[:MAX_REVIEWS])
    if len(sample) < 5:
        return []
    prompt = {"reviews": [{"i": i, "text": r.text[:MAX_CHARS]} for i, r in enumerate(sample)]}
    reply = await groq.json_chat(SYSTEM, json.dumps(prompt, ensure_ascii=False), model=model)
    def listed(key: str) -> list:
        value = reply.get(key)
        return value if isinstance(value, list) else []

    complaints = listed("complaints") or listed("themes")  # "themes" is the older reply shape
    return [
        *build_review_themes(restaurant, source_url, sample, complaints, "complaint"),
        *build_review_themes(restaurant, source_url, sample, listed("praises"), "praise"),
    ]
