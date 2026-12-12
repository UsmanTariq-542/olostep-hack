"""Turn a candidate's facts into a title and a short 'why'. Groq phrases it; code checks it; templates back it up."""
from __future__ import annotations

import json
from dataclasses import dataclass

from rivalbite.brief.candidates import Candidate
from rivalbite.brief.validate import brand_token, is_grounded
from rivalbite.llm.groq import GroqError
from rivalbite.match.llm_match import JsonChat
from rivalbite.models import ActionKind

SYSTEM = (
    "You write one recommendation for the owner of a fast-food restaurant in Lahore, from facts about nearby rivals. "
    "Use ONLY the facts given. Never add numbers, restaurant names, prices or claims that are not in the facts. "
    "Do not promise sales or revenue. Do not call a rival weak or strong unless a fact says so. "
    "The direction must match the facts: if the owner's price is 'above' the rivals, suggest reviewing or testing a lower price "
    "or a value deal; if 'below', suggest holding the price or testing a small rise, and say the rivals are higher. "
    "For a rival weakness, suggest how the owner can show they do not have that problem, without exaggerating. "
    "For a rival deal, suggest testing a similar deal. Reply with a JSON object: "
    "{\"title\": \"<imperative, at most 8 words>\", \"why\": \"<one or two plain sentences using the facts>\"}."
)
MAX_ATTEMPTS = 2


@dataclass(frozen=True)
class Phrasing:
    title: str
    why: str
    via_llm: bool
    llm_failed: bool = False


def template(c: Candidate) -> tuple[str, str]:
    f = c.facts
    if c.kind is ActionKind.price_gap:
        return (f"Review your {f['item']} price",
                f"Your {f['item']} is Rs. {f['own_price_pkr']}, {f['gap_percent']}% {f['direction']} the median of "
                f"Rs. {f['rival_median_pkr']} across {f['rival_count']} rivals.")
    if c.kind is ActionKind.rival_deal:
        names = ", ".join(r["restaurant"] for r in f["rivals"])
        tail = "no such deal is listed for you" if f["owner_deals_checked"] else "your own deals could not be checked"
        return (f"Consider a {f['deal_type']} deal", f"{f['rival_count']} rivals ({names}) run {f['deal_type']} deals; {tail}.")
    if c.kind is ActionKind.rival_weakness:
        return (f"Win customers from {f['restaurant']}",
                f"{f['mentions']} of {f['reviews_read']} recent reviews of {f['restaurant']} mention {f['theme']}.")
    return (f"Fix {f['theme']}", f"{f['mentions']} of {f['reviews_read']} recent reviews of your restaurant mention {f['theme']}.")


async def phrase_candidate(
    groq: JsonChat | None, c: Candidate, other_restaurants: list[str], *, model: str | None = None
) -> Phrasing:
    forbidden = [t for t in (brand_token(n) for n in other_restaurants if n not in c.restaurants) if t]
    if groq is not None:
        prompt = json.dumps({"kind": c.kind.value, "facts": c.facts}, ensure_ascii=False)
        for _ in range(MAX_ATTEMPTS):
            try:
                reply = await groq.json_chat(SYSTEM, prompt, model=model)
            except GroqError:
                title, why = template(c)
                return Phrasing(title, why, via_llm=False, llm_failed=True)
            title, why = reply.get("title"), reply.get("why")
            if (isinstance(title, str) and isinstance(why, str) and title.strip() and why.strip()
                    and len(title) <= 90 and is_grounded(f"{title} {why}", c.facts, forbidden)):
                return Phrasing(title.strip(), why.strip(), via_llm=True)
    title, why = template(c)
    return Phrasing(title, why, via_llm=False)
