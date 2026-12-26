"""
ingestion.py — Review ingestion router.

Fetches public reviews (read-only) and stores them in SQLite.
No review or rating is ever posted to Google Play Store.
"""
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import AppMeta, Review
from schemas import IngestRequest
from services.analysis_service import AnalysisService
from services.rag_service import rebuild_index
from services.scraper import ScrapeService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ingest", tags=["ingestion"])

_scraper = ScrapeService()
_analyser = AnalysisService()


@router.post("/")
def ingest_reviews(request: IngestRequest, db: Session = Depends(get_db)):
    """
    Fetch reviews for a package (or use demo dataset), upsert into DB,
    run analysis on newly stored reviews, and rebuild the RAG index.
    """
    package = request.package_name

    if request.use_demo:
        # Force demo dataset regardless of live-scrape capability
        scraper = ScrapeService()
        reviews_raw = scraper._load_sample()
        from services.scraper import _normalize
        reviews = [_normalize(r, package) for r in reviews_raw]
        # Deduplicate
        seen: set[str] = set()
        unique: list[dict] = []
        for rev in reviews:
            if rev["id"] and rev["id"] not in seen:
                seen.add(rev["id"])
                unique.append(rev)
        reviews = unique
        source = "demo"
    else:
        reviews = _scraper.fetch_reviews(package)
        source = "live"

    fetched = len(reviews)
    stored = 0

    for rev in reviews:
        existing = db.get(Review, rev["id"])
        if existing:
            continue  # skip duplicates

        analysis = _analyser.analyse(rev)
        new_review = Review(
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
        )
        db.add(new_review)
        stored += 1

    db.commit()

    # Update AppMeta
    meta = db.get(AppMeta, package)
    if meta:
        meta.last_fetched = datetime.now(timezone.utc).isoformat()
        meta.total_reviews = (
            db.query(Review).filter(Review.app_package == package).count()
        )
    else:
        db.add(
            AppMeta(
                package_name=package,
                last_fetched=datetime.now(timezone.utc).isoformat(),
                total_reviews=(
                    db.query(Review).filter(Review.app_package == package).count()
                ),
            )
        )
    db.commit()

    # Rebuild RAG index for this package
    all_reviews = (
        db.query(Review).filter(Review.app_package == package).all()
    )
    rebuild_index(
        [
            {"id": r.id, "text": r.text, "rating": r.rating, "app_package": r.app_package}
            for r in all_reviews
        ]
    )

    return {"package": package, "fetched": fetched, "stored": stored, "source": source}
