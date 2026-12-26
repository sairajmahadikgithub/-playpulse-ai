"""
schemas.py — Pydantic v2 request/response models for PlayPulse AI.
"""
from typing import Any, Optional

from pydantic import BaseModel


class IngestRequest(BaseModel):
    package_name: str
    use_demo: bool = False


class ReviewOut(BaseModel):
    id: str
    app_package: str
    author: Optional[str] = None
    rating: int
    text: str
    date: Optional[str] = None
    language: Optional[str] = None
    sentiment: Optional[str] = None
    topic: Optional[str] = None
    urgency: Optional[str] = None
    is_spam: bool = False
    reply_text: Optional[str] = None
    reply_status: str = "none"

    model_config = {"from_attributes": True}


class AnalysisResult(BaseModel):
    review_id: str
    sentiment: str
    topic: str
    urgency: str
    is_spam: bool


class ReplyRequest(BaseModel):
    review_id: str
    language: str = "en"
    style: str = "support"


class ReplyOut(BaseModel):
    review_id: str
    reply_text: str
    style: str


class CompetitorRequest(BaseModel):
    package_a: str
    package_b: str


class ChatRequest(BaseModel):
    question: str
    package_name: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[dict]


class ReviewsPage(BaseModel):
    """Paginated reviews payload used by the frontend /api/reviews endpoint."""
    reviews: list[ReviewOut]
    total: int
    page: int
    page_size: int


class AlertStatus(BaseModel):
    package_name: str
    spike_detected: bool
    one_two_star_count: int
    crash_mentions: int
    # Frontend-friendly aliases (kept optional so both shapes stay valid)
    low_star_count: Optional[int] = None
    crash_count: Optional[int] = None
