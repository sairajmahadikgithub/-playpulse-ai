"""
chatbot.py — 'Ask Your Reviews' RAG chatbot endpoint.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import ChatRequest, ChatResponse
from services.rag_service import query_index

router = APIRouter(prefix="/api/chat", tags=["chatbot"])


@router.post("/", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    Answer a natural-language question grounded in stored reviews.
    Returns cited review snippets; abstains if evidence is insufficient.
    """
    result = query_index(
        question=request.question,
        package_name=request.package_name,
        db_session=db,
    )
    return ChatResponse(
        answer=result["answer"],
        citations=result["citations"],
    )
