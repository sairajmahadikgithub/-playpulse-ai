"""
analysis.py — Review listing, stats, and alert endpoints.

Exposes BOTH route shapes for the same underlying queries:
  - path-style:   /api/analysis/reviews/{package_name}, /stats/{...}, /alerts/{...}
  - query-style:  /api/reviews?package_name=..., /api/stats?..., /api/alerts?...

Both resolve the package through normalize_package(), so a package stored by
ingestion is always found — and a package with no data returns 200 with an
empty payload instead of 404.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Review
from schemas import AlertStatus, ReviewOut, ReviewsPage
from services.package_utils import normalize_package

router = APIRouter(prefix="/api", tags=["analysis"])


# ---------------------------------------------------------------------------
# Shared query helpers
# ---------------------------------------------------------------------------

def _base_reviews_query(
    db: Session,
    package_name: str,
    sentiment: str | None,
    topic: str | None,
    spam: bool | None,
):
    """Return a filtered SQLAlchemy query over reviews for a package."""
    pkg = normalize_package(package_name)
    q = db.query(Review).filter(Review.app_package == pkg)
    if sentiment:
        q = q.filter(Review.sentiment == sentiment)
    if topic:
        q = q.filter(Review.topic == topic)
    if spam is not None:
        q = q.filter(Review.is_spam == spam)  # noqa: E712
    return pkg, q


def _build_stats(package_name: str, reviews: list[Review]) -> dict:
    """Aggregate review stats; includes frontend-friendly key aliases."""
    pkg = normalize_package(package_name)
    total = len(reviews)

    by_sentiment: dict[str, int] = {}
    by_topic: dict[str, int] = {}
    by_rating: dict[str, int] = {}
    spam_count = 0
    rating_sum = 0

    for r in reviews:
        s = r.sentiment or "unknown"
        by_sentiment[s] = by_sentiment.get(s, 0) + 1
        t = r.topic or "unknown"
        by_topic[t] = by_topic.get(t, 0) + 1
        key = str(r.rating)
        by_rating[key] = by_rating.get(key, 0) + 1
        rating_sum += r.rating or 0
        if r.is_spam:
            spam_count += 1

    alert = _compute_alert(pkg, reviews)

    return {
        "package_name": pkg,
        "total": total,
        "total_reviews": total,
        "avg_rating": round(rating_sum / total, 2) if total else 0,
        "by_sentiment": by_sentiment,
        "sentiment_breakdown": by_sentiment,
        "by_topic": by_topic,
        "topic_breakdown": by_topic,
        "by_rating": by_rating,
        "spam_count": spam_count,
        "alert_count": 1 if alert.spike_detected else 0,
        "alert": alert.model_dump(),
    }


# ---------------------------------------------------------------------------
# Path-style routes (kept for API consumers and tests)
# ---------------------------------------------------------------------------

@router.get("/analysis/reviews/{package_name}", response_model=list[ReviewOut])
def get_reviews_path(
    package_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sentiment: str | None = Query(None),
    topic: str | None = Query(None),
    spam: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """Return paginated reviews for a package, with optional filters."""
    _, q = _base_reviews_query(db, package_name, sentiment, topic, spam)
    offset = (page - 1) * page_size
    return q.offset(offset).limit(page_size).all()


@router.get("/analysis/stats/{package_name}")
def get_stats_path(package_name: str, db: Session = Depends(get_db)):
    """Return aggregate analysis stats for a package."""
    pkg, q = _base_reviews_query(db, package_name, None, None, None)
    return _build_stats(pkg, q.all())


@router.get("/analysis/alerts/{package_name}", response_model=AlertStatus)
def get_alerts_path(package_name: str, db: Session = Depends(get_db)):
    """Return spike alert status for a package (last 7 days window)."""
    pkg, q = _base_reviews_query(db, package_name, None, None, None)
    return _compute_alert(pkg, q.all())


# ---------------------------------------------------------------------------
# Query-param routes (used by the frontend dashboard)
# ---------------------------------------------------------------------------

@router.get("/reviews", response_model=ReviewsPage)
def get_reviews_query(
    package_name: str = Query(...),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sentiment: str | None = Query(None),
    topic: str | None = Query(None),
    spam: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """Paginated reviews payload for the frontend ({reviews, total})."""
    _, q = _base_reviews_query(db, package_name, sentiment, topic, spam)
    total = q.count()
    offset = (page - 1) * page_size
    rows = q.offset(offset).limit(page_size).all()
    return ReviewsPage(
        reviews=[ReviewOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats")
def get_stats_query(package_name: str = Query(...), db: Session = Depends(get_db)):
    """Aggregate stats; empty-but-200 for packages with no data."""
    pkg, q = _base_reviews_query(db, package_name, None, None, None)
    return _build_stats(pkg, q.all())


@router.get("/alerts", response_model=AlertStatus)
def get_alerts_query(package_name: str = Query(...), db: Session = Depends(get_db)):
    """Spike alert status; empty-but-200 for packages with no data."""
    pkg, q = _base_reviews_query(db, package_name, None, None, None)
    return _compute_alert(pkg, q.all())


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
        low_star_count=one_two_star,
        crash_count=crash_count,
    )
