"""
ingestion.py — Review ingestion router.

Fetches public reviews (read-only) and stores them in SQLite.
No review or rating is ever posted to Google Play Store.

Route notes:
  - POST /api/ingest     (canonical, no trailing slash — avoids 307 redirects)
  - POST /api/ingest/    (kept for backward compatibility with older clients/tests)
  - GET  /api/apps       (lists ingested packages; declared in main.py)
"""
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import AppMeta, Review
from schemas import IngestRequest
from services.analysis_service import AnalysisService
from services.package_utils import normalize_package
from services.rag_service import rebuild_index
from services.scraper import ScrapeService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ingest", tags=["ingestion"])

_scraper = ScrapeService()
_analyser = AnalysisService()


@router.post("")
@router.post("/")
def ingest_reviews(request: IngestRequest, db: Session = Depends(get_db)):
    """
    Fetch reviews for a package (or use demo dataset), upsert into DB,
    run analysis on newly stored reviews, and rebuild the RAG index.

    The package is canonicalized (URL -> package name extraction, trimming)
    BEFORE storage, and the canonical package_name is returned so clients use
    exactly the key every other endpoint queries.
    """
    package = normalize_package(request.package_name)
    if not package:
        raise HTTPException(status_code=400, detail="package_name is required")

    if request.use_demo:
        # Force demo dataset regardless of live-scrape capability
        scraper = ScrapeService()
        reviews_raw = scraper._load_sample()
        from services.scraper import _normalize

        reviews = [_normalize(r, package) for r in reviews_raw]
        source = "demo"
    else:
        reviews = _scraper.fetch_reviews(package)
        # Truthful source: "live", or "demo" if the scraper fell back
        source = getattr(_scraper, "last_source", "live")

    # Deduplicate
    seen: set[str] = set()
    unique: list[dict] = []
    for rev in reviews:
        if rev["id"] and rev["id"] not in seen:
            seen.add(rev["id"])
            unique.append(rev)
    reviews = unique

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

    # Update AppMeta under the SAME canonical key the reviews are stored under
    meta = db.get(AppMeta, package)
    total_reviews = (
        db.query(Review).filter(Review.app_package == package).count()
    )
    if meta:
        meta.last_fetched = datetime.now(timezone.utc).isoformat()
        meta.total_reviews = total_reviews
    else:
        db.add(
            AppMeta(
                package_name=package,
                last_fetched=datetime.now(timezone.utc).isoformat(),
                total_reviews=total_reviews,
            )
        )
    db.commit()

    # Rebuild RAG index for this package (package-scoped)
    all_reviews = db.query(Review).filter(Review.app_package == package).all()
    rebuild_index(
        [
            {
                "id": r.id,
                "text": r.text,
                "rating": r.rating,
                "date": r.date,
                "app_package": r.app_package,
                "language": r.language,
                "sentiment": r.sentiment,
                "topic": r.topic,
                "is_spam": bool(r.is_spam),
            }
            for r in all_reviews
        ],
        package_name=package,
    )

    return {
        "package": package,
        "package_name": package,
        "fetched": fetched,
        "stored": stored,
        "count": stored,
        "source": source,
    }


def _list_apps(db: Session) -> list[dict]:
    """Return every ingested package with its review count."""
    rows = db.query(AppMeta).all()
    return [
        {
            "package_name": m.package_name,
            "last_fetched": m.last_fetched,
            "total_reviews": m.total_reviews,
        }
        for m in rows
    ]
