"""
release_notes.py — Generate Play Store release notes and social media drafts
                   from top positive reviews.

All output is DRAFT ONLY — post manually.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models import Review
from services.ai_service import AIService
from services.package_utils import normalize_package

router = APIRouter(prefix="/api/release-notes", tags=["release_notes"])

_ai = AIService()


class ReleaseNotesRequest(BaseModel):
    package_name: str


@router.post("/generate")
def generate_release_notes(
    request: ReleaseNotesRequest, db: Session = Depends(get_db)
):
    """
    Fetch top 10 positive reviews for the package and generate:
    - Play Store 'What's New' release notes
    - A short social media promotional draft

    All output is DRAFT ONLY — human must post manually.
    """
    package = normalize_package(request.package_name)
    positive_reviews = (
        db.query(Review)
        .filter(
            Review.app_package == package,
            Review.sentiment == "positive",
            Review.is_spam == False,  # noqa: E712
        )
        .order_by(Review.rating.desc())
        .limit(10)
        .all()
    )

    source_ids = [r.id for r in positive_reviews]
    texts = [r.text for r in positive_reviews]

    release_notes = _ai.generate_release_notes(texts)
    social_draft = _ai.generate_social_draft(texts)

    return {
        "package_name": package,
        "release_notes": release_notes,
        "social_draft": social_draft,
        "source_review_ids": source_ids,
        "note": "DRAFT ONLY — post manually in Play Console and social channels",
    }
