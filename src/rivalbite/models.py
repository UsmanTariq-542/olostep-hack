"""Shared data contracts. The single source of truth between backend and frontend.

Change this file only with both developers' agreement (see specs/README.md).
Field names here match specs/contracts.md and the generated OpenAPI spec.
"""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


# ---------- enums ----------
class RunStatus(StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    insufficient_data = "insufficient_data"  # fewer than 2 competitors yielded data


class CompetitorStatus(StrEnum):
    pending = "pending"
    scraping = "scraping"
    done = "done"
    failed = "failed"


class Level(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class ActionKind(StrEnum):
    price_gap = "price_gap"
    rival_deal = "rival_deal"
    rival_weakness = "rival_weakness"
    own_complaint = "own_complaint"


class PriceSource(StrEnum):
    foodpanda = "foodpanda"
    website = "website"
    manual = "manual"


# ---------- auth ----------
class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- setup ----------
class ServiceArea(BaseModel):
    id: str
    name: str
    neighbours: list[str]  # ids of neighbouring areas


class BasketItem(BaseModel):
    id: str  # e.g. "pizza_medium"
    label: str  # e.g. "Medium classic pizza"


class BusinessIn(BaseModel):
    name: str
    website: str | None = None
    foodpanda_url: str | None = None
    service_area_id: str


class Business(BusinessIn):
    id: int


class BasketPrice(BaseModel):
    basket_item_id: str
    price_pkr: int | None  # None = unknown, Owner must fill in
    source: PriceSource
    is_minimum: bool = False  # parsed from "From Rs. 649"


class BasketPricesIn(BaseModel):
    prices: list[BasketPrice]


# ---------- competitors ----------
class Competitor(BaseModel):
    id: int | None = None
    name: str
    foodpanda_url: str
    included: bool = True
    rating: float | None = None
    review_count: str | None = None  # kept as text, e.g. "5000+"
    similarity_reason: str | None = None


class CompetitorSetIn(BaseModel):
    competitors: list[Competitor] = Field(max_length=5)


# ---------- snapshots (scraped data) ----------
class MenuItem(BaseModel):
    name: str
    size: str | None = None
    price_pkr: int | None = None
    is_minimum: bool = False
    category: str | None = None
    basket_item_id: str | None = None  # set by basket matching


class Deal(BaseModel):
    text: str
    price_pkr: int | None = None
    was_price_pkr: int | None = None


class Review(BaseModel):
    text: str
    date: str | None = None
    rating: float | None = None  # usually missing on Foodpanda


class Snapshot(BaseModel):
    restaurant: str
    source_url: str
    fetched_at: datetime
    rating: float | None = None
    review_count: str | None = None
    menu_items: list[MenuItem] = []
    deals: list[Deal] = []
    reviews: list[Review] = []


class ReviewQuote(BaseModel):
    text: str  # verbatim, original language
    source_url: str


class ReviewTheme(BaseModel):
    restaurant: str
    theme: str  # English label, e.g. "late delivery"
    count: int
    quotes: list[ReviewQuote]
    sentiment: str = "complaint"  # "complaint" or "praise"


# ---------- runs ----------
class CompetitorProgress(BaseModel):
    name: str
    status: CompetitorStatus
    error: str | None = None


class RunOut(BaseModel):
    id: int
    business_id: int
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None = None
    progress: list[CompetitorProgress] = []
    credits_used: int | None = None
    message: str | None = None  # e.g. why insufficient_data


# ---------- action brief ----------
class Evidence(BaseModel):
    kind: str  # "link" | "quote"
    text: str | None = None
    url: str
    label: str | None = None  # whose it is, e.g. "Review of Delish (competitor)" or "Your customers' review"


class Action(BaseModel):
    rank: int
    kind: ActionKind
    title: str
    why: str  # uses only computed numbers
    evidence: list[Evidence] = Field(min_length=1)
    confidence: Level
    effort: Level


class UnavailableCompetitor(BaseModel):
    name: str
    reason: str


class ChangeItem(BaseModel):
    kind: str  # "price" | "deal_added" | "deal_removed" | "rating" | "theme"
    restaurant: str
    description: str
    before: str | None = None
    after: str | None = None


class ChangeLog(BaseModel):
    previous_run_id: int
    changes: list[ChangeItem]  # empty list = "nothing changed"


class CompetitorPoint(BaseModel):
    text: str  # built by code from facts, never by the LLM
    evidence: list[Evidence]


class CompetitorReport(BaseModel):
    """One competitor on its own: what it does better than the Owner, and where the Owner has an opening."""
    name: str
    source_url: str
    rating: float | None = None
    strengths: list[CompetitorPoint] = []
    opportunities: list[CompetitorPoint] = []


class ActionBrief(BaseModel):
    run_id: int
    generated_at: datetime
    actions: list[Action] = Field(min_length=1, max_length=5)  # usually 3 to 5; fewer when little is evidence-backed
    unavailable: list[UnavailableCompetitor] = []
    change_log: ChangeLog | None = None  # None on the first run
    prose_available: bool = True  # False when Groq failed: facts table only
    competitor_reports: list[CompetitorReport] = []  # one per competitor that was collected
