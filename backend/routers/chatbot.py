"""
chatbot.py — 'Ask Your Reviews' chatbot endpoint.

Exposes POST /api/chat/query (frontend) and POST /api/chat/ (compat/tests).
Both resolve the package through normalize_package(); answer synthesis and
retrieval live in services/chat_service.py.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import ChatRequest, ChatResponse
from services.chat_service import answer_question

router = APIRouter(prefix="/api/chat", tags=["chatbot"])


def _answer(request: ChatRequest, db: Session) -> ChatResponse:
    """Shared handler: synthesized answer with citations, abstains if thin."""
    result = answer_question(
        question=request.question,
        package_name=request.package_name,
        db_session=db,
    )
    return ChatResponse(
        answer=result["answer"],
        citations=result["citations"],
    )


@router.post("/query", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """Answer a natural-language question grounded in stored reviews."""
    return _answer(request, db)


@router.post("/", response_model=ChatResponse)
def chat_compat(request: ChatRequest, db: Session = Depends(get_db)):
    """Trailing-slash variant kept for existing clients/tests."""
    return _answer(request, db)
