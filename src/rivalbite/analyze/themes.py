"""Build Review Themes from indexed model output and original reviews."""

from collections.abc import Sequence

from rivalbite.models import Review, ReviewQuote, ReviewTheme


def build_review_themes(
    restaurant: str,
    source_url: str,
    reviews: Sequence[Review],
    proposals: Sequence[object],
    sentiment: str = "complaint",
) -> list[ReviewTheme]:
    if len(reviews) < 5:
        return []

    by_label: dict[str, tuple[str, set[int]]] = {}
    for proposal in proposals:
        if not isinstance(proposal, dict):
            continue
        label = proposal.get("label")
        indices = proposal.get("review_indices")
        if not isinstance(label, str) or not label.strip() or not isinstance(indices, list):
            continue
        label = " ".join(label.split())
        _, valid = by_label.setdefault(label.casefold(), (label, set()))
        valid.update(
            index for index in indices
            if type(index) is int and 0 <= index < len(reviews) and reviews[index].text.strip()
        )

    themes = []
    for label, indices in sorted(by_label.values(), key=lambda entry: (-len(entry[1]), entry[0])):
        if len(indices) < 2:
            continue
        quotes = [
            ReviewQuote(text=reviews[index].text, source_url=source_url)
            for index in sorted(indices)[:2]
        ]
        themes.append(ReviewTheme(restaurant=restaurant, theme=label, count=len(indices), quotes=quotes, sentiment=sentiment))
        if len(themes) == 5:
            break
    return themes
