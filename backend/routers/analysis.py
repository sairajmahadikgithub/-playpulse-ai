"""
analysis.py — Review listing, stats, and alert endpoints.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Review
from schemas import AlertStatus, ReviewOut

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.get("/reviews/{package_name}", response_model=list[ReviewOut])
def get_reviews(
    package_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sentiment: str | None = Query(None),
    topic: str | None = Query(None),
    spam_filter: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """Return paginated reviews for a package, with optional filters."""
    q = db.query(Review).filter(Review.app_package == package_name)
    if sentiment:
        q = q.filter(Review.sentiment == sentiment)
    if topic:
        q = q.filter(Review.topic == topic)
    if spam_filter is not None:
        q = q.filter(Review.is_spam == spam_filter)
    offset = (page - 1) * page_size
    return q.offset(offset).limit(page_size).all()


@router.get("/stats/{package_name}")
def get_stats(package_name: str, db: Session = Depends(get_db)):
    """Return aggregate analysis stats for a package."""
    reviews = db.query(Review).filter(Review.app_package == package_name).all()
    total = len(reviews)

    by_sentiment: dict[str, int] = {}
    by_topic: dict[str, int] = {}
    by_rating: dict[str, int] = {}
    spam_count = 0

    for r in reviews:
        # Sentiment
        s = r.sentiment or "unknown"
        by_sentiment[s] = by_sentiment.get(s, 0) + 1
        # Topic
        t = r.topic or "unknown"
        by_topic[t] = by_topic.get(t, 0) + 1
        # Rating
        key = str(r.rating)
        by_rating[key] = by_rating.get(key, 0) + 1
        # Spam
        if r.is_spam:
            spam_count += 1

    # Inline alert check
    alert = _compute_alert(package_name, reviews)

    return {
        "package_name": package_name,
        "total": total,
        "by_sentiment": by_sentiment,
        "by_topic": by_topic,
        "by_rating": by_rating,
        "spam_count": spam_count,
        "alert": alert,
    }


@router.get("/alerts/{package_name}", response_model=AlertStatus)
def get_alerts(package_name: str, db: Session = Depends(get_db)):
    """Return spike alert status for a package (last 7 days window)."""
    reviews = db.query(Review).filter(Review.app_package == package_name).all()
    alert = _compute_alert(package_name, reviews)
    return alert


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _compute_alert(package_name: str, reviews: list[Review]) -> AlertStatus:
    """
    Count 1-2 star reviews and crash-topic reviews.
    spike_detected = True if one_two_star_count > 10 OR crash_mentions > 5.
    Uses all stored reviews (date parsing is best-effort).
    """
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=7)).date()

    one_two_star = 0
    crash_count = 0

    for r in reviews:
        # Best-effort date filter
        in_window = True
        if r.date:
            try:
                rev_date = datetime.fromisoformat(r.date[:10]).date()
                in_window = rev_date >= cutoff_date
            except ValueError:
                in_window = True  # keep if date unparseable

        if in_window:
            if r.rating in (1, 2):
                one_two_star += 1
            if r.topic == "crash":
                crash_count += 1

    spike = one_two_star > 10 or crash_count > 5
    return AlertStatus(
        package_name=package_name,
        spike_detected=spike,
        one_two_star_count=one_two_star,
        crash_mentions=crash_count,
    )
