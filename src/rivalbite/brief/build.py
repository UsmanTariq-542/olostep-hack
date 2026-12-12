"""Assemble the Action Brief from candidates. Returns None when there is nothing evidence-backed to say."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from rivalbite.brief.candidates import build_candidates
from rivalbite.brief.phrase import phrase_candidate
from rivalbite.brief.reports import build_reports
from rivalbite.match.llm_match import JsonChat
from rivalbite.models import (
    Action,
    ActionBrief,
    BasketPrice,
    ChangeLog,
    ReviewTheme,
    Snapshot,
    UnavailableCompetitor,
)


async def build_brief(
    *,
    run_id: int,
    own_name: str,
    own_prices: Sequence[BasketPrice],
    own_snapshot: Snapshot | None,
    own_themes: Sequence[ReviewTheme],
    rivals: Sequence[Snapshot],
    rival_themes: Sequence[ReviewTheme],
    unavailable: Sequence[UnavailableCompetitor],
    change_log: ChangeLog | None,
    groq: JsonChat | None,
    model: str | None = None,
    now: datetime | None = None,
) -> ActionBrief | None:
    candidates = build_candidates(own_name, own_prices, own_snapshot, own_themes, rivals, rival_themes)
    if not candidates:
        return None
    everyone = [r.restaurant for r in rivals] + [own_name]
    actions: list[Action] = []
    groq_failed = groq is None
    active = groq
    for rank, c in enumerate(candidates, start=1):
        phrasing = await phrase_candidate(active, c, everyone, model=model)
        if phrasing.llm_failed:
            groq_failed, active = True, None  # stop calling Groq for the remaining Actions
        actions.append(Action(rank=rank, kind=c.kind, title=phrasing.title, why=phrasing.why, evidence=c.evidence,
                              confidence=c.confidence, effort=c.effort))
    return ActionBrief(run_id=run_id, generated_at=now or datetime.now(UTC), actions=actions,
                       unavailable=list(unavailable), change_log=change_log, prose_available=not groq_failed,
                       competitor_reports=build_reports(rivals, own_name, own_prices, own_snapshot, [*rival_themes, *own_themes]))
