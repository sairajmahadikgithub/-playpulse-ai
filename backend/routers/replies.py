"""
replies.py — Reply copilot endpoints.

IMPORTANT COMPLIANCE NOTE:
Replies are drafts only — human must post manually in Play Console.
No code path in this router (or anywhere in the application) posts
reviews, ratings, or replies to Google Play Store. All generated text
is for human review and manual copy-paste only.
"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from database import get_db
from models import Review
from schemas import ReplyOut, ReplyRequest
from services.ai_service import AIService
from services.package_utils import normalize_package

router = APIRouter(prefix="/api/replies", tags=["replies"])

_ai = AIService()


@router.post("/generate", response_model=ReplyOut)
def generate_reply(request: ReplyRequest, db: Session = Depends(get_db)):
    """
    Generate a draft reply for a review.
    The reply is DRAFT ONLY — the user must post it manually in Play Console.
    """
    review = db.get(Review, request.review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    reply_text = _ai.generate_reply(
        review_text=review.text,
        language=request.language,
        style=request.style,
        sentiment=review.sentiment or "neutral",
    )

    # Persist draft (status remains 'none' until approved)
    review.reply_text = reply_text
    db.commit()

    return ReplyOut(
        review_id=request.review_id,
        reply_text=reply_text,
        style=request.style,
    )


@router.post("/approve/{review_id}")
@router.post("/{review_id}/approve")
def approve_reply(review_id: str, db: Session = Depends(get_db)):
    """
    Mark a reply as approved. The reply is still DRAFT ONLY —
    the human must copy and post it manually in Play Console.
    """
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    if not review.reply_text:
        raise HTTPException(status_code=400, detail="No reply text to approve")

    review.reply_status = "approved"
    db.commit()
    return {"review_id": review_id, "status": "approved", "note": "Post manually in Play Console."}


@router.get("/export/{package_name}")
def export_replies(package_name: str, db: Session = Depends(get_db)):
    return _export_replies(package_name, db)


@router.get("/export")
def export_replies_query(package_name: str, db: Session = Depends(get_db)):
    """Query-param variant used by the frontend (?package_name=...)."""
    return _export_replies(package_name, db)


def _export_replies(package_name: str, db: Session):
    """
    Export all approved replies as JSON (with CSV header comment).
    Returns all reviews that have an approved reply for the package.
    These are DRAFT ONLY — post manually in Play Console.
    """
    package = normalize_package(package_name)
    reviews = (
        db.query(Review)
        .filter(
            Review.app_package == package,
            Review.reply_status == "approved",
        )
        .all()
    )

    rows = [
        {
            "review_id": r.id,
            "author": r.author,
            "rating": r.rating,
            "review_text": r.text,
            "reply_text": r.reply_text,
            "reply_status": r.reply_status,
            "note": "DRAFT ONLY — post manually in Play Console",
        }
        for r in reviews
    ]

    return JSONResponse(
        content={
            "package_name": package,
            "export_note": "DRAFT ONLY — human must post manually in Play Console",
            "count": len(rows),
            "replies": rows,
        }
    )
