"""
competitor.py — Side-by-side competitor comparison endpoint.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import Review
from schemas import CompetitorRequest
from services.ai_service import AIService
from services.package_utils import normalize_package
from services.scraper import ScrapeService
from services.analysis_service import AnalysisService

router = APIRouter(prefix="/api/competitor", tags=["competitor"])

_ai = AIService()
_scraper = ScrapeService()
_analyser = AnalysisService()


def _get_or_fetch_stats(package: str, db: Session) -> dict:
    """Return per-package aggregate stats, fetching if not yet in DB."""
    package = normalize_package(package)
    reviews = db.query(Review).filter(Review.app_package == package).all()

    if not reviews:
        # Attempt to ingest reviews into DB on-the-fly
        raw = _scraper.fetch_reviews(package)
        from models import Review as ReviewModel
        for rev in raw:
            if db.get(ReviewModel, rev["id"]):
                continue
            analysis = _analyser.analyse(rev)
            db.add(ReviewModel(
                id=rev["id"],
                app_package=rev["app_package"],
                author=rev.get("author", ""),
                rating=rev["rating"],
                text=rev["text"],
                date=rev.get("date", ""),
                language=rev.get("language", ""),
                sentiment=analysis["sentiment"],
                topic=analysis["topic"],
                urgency=analysis["urgency"],
                is_spam=analysis["is_spam"],
            ))
        db.commit()
        reviews = db.query(Review).filter(Review.app_package == package).all()

    total = len(reviews)
    avg_rating = round(sum(r.rating for r in reviews) / total, 2) if total else 0

    sentiment_breakdown: dict[str, int] = {}
    top_topics: dict[str, int] = {}
    for r in reviews:
        s = r.sentiment or "unknown"
        sentiment_breakdown[s] = sentiment_breakdown.get(s, 0) + 1
        t = r.topic or "unknown"
        top_topics[t] = top_topics.get(t, 0) + 1

    return {
        "package": package,
        "package_name": package,
        "total_reviews": total,
        "review_count": total,
        "avg_rating": avg_rating,
        "sentiment_breakdown": sentiment_breakdown,
        "top_topics": [t for t, _ in sorted(top_topics.items(), key=lambda kv: -kv[1])],
        "top_topic_counts": dict(sorted(top_topics.items(), key=lambda kv: -kv[1])),
    }


@router.post("/compare")
def compare_competitors(request: CompetitorRequest, db: Session = Depends(get_db)):
    """Compare two apps side-by-side on sentiment, rating, and top topics."""
    stats_a = _get_or_fetch_stats(request.package_a, db)
    stats_b = _get_or_fetch_stats(request.package_b, db)

    summary = _ai.generate_competitor_summary(stats_a, stats_b)

    return {
        "package_a": stats_a,
        "package_b": stats_b,
        # Frontend-friendly aliases (app_a/app_b/summary)
        "app_a": stats_a,
        "app_b": stats_b,
        "summary": summary,
        "ai_summary": summary,
        "sentiment_gap": {
            "positive_delta": (
                stats_a["sentiment_breakdown"].get("positive", 0)
                - stats_b["sentiment_breakdown"].get("positive", 0)
            ),
            "negative_delta": (
                stats_a["sentiment_breakdown"].get("negative", 0)
                - stats_b["sentiment_breakdown"].get("negative", 0)
            ),
        },
    }
