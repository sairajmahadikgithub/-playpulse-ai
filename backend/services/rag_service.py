"""
rag_service.py — TF-IDF based retrieval-augmented generation service.

Provides semantic search over stored reviews using sklearn TfidfVectorizer
and cosine similarity. Falls back to abstention when evidence is thin.
"""
import logging
from typing import TYPE_CHECKING

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_ABSTAIN_RESPONSE = {
    "answer": "I do not have enough review evidence to answer that.",
    "citations": [],
}
_MIN_SIMILARITY = 0.15


class RAGService:
    """In-memory TF-IDF index over review texts (scoped per package)."""

    def __init__(self):
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None  # sparse matrix
        self._reviews: list[dict] = []
        self._indexed_package: str | None = None

    def index_reviews(self, reviews: list[dict], package_name: str | None = None) -> None:
        """Build (or rebuild) the TF-IDF index from a list of review dicts."""
        self._indexed_package = package_name
        if not reviews:
            self._vectorizer = None
            self._matrix = None
            self._reviews = []
            return

        texts = [r.get("text", "") for r in reviews]
        self._vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2))
        self._matrix = self._vectorizer.fit_transform(texts)
        self._reviews = reviews
        logger.info("RAG index built over %d reviews.", len(reviews))

    def query(self, question: str, top_k: int = 5) -> dict:
        """
        Return top_k review snippets relevant to the question.
        Abstains if max cosine similarity < 0.15 or index is empty.
        """
        if self._vectorizer is None or self._matrix is None or not self._reviews:
            return _ABSTAIN_RESPONSE

        q_vec = self._vectorizer.transform([question])
        sims = cosine_similarity(q_vec, self._matrix).flatten()

        if sims.max() < _MIN_SIMILARITY:
            return _ABSTAIN_RESPONSE

        top_indices = np.argsort(sims)[::-1][:top_k]
        citations = []
        for idx in top_indices:
            if sims[idx] < _MIN_SIMILARITY:
                break
            rev = self._reviews[idx]
            citations.append(
                {
                    "review_id": rev.get("id", ""),
                    "snippet": rev.get("text", "")[:120],
                    "score": float(round(sims[idx], 4)),
                    "rating": rev.get("rating"),
                }
            )

        if not citations:
            return _ABSTAIN_RESPONSE

        # Build a simple answer from the top citation
        top_snippet = citations[0]["snippet"]
        answer = (
            f"Based on user reviews: \"{top_snippet}\" "
            f"(and {len(citations) - 1} more related review(s))."
        )
        return {"answer": answer, "citations": citations}


# ---------------------------------------------------------------------------
# Module-level singleton and helper functions used by routers
# ---------------------------------------------------------------------------

_rag_service = RAGService()


def rebuild_index(reviews: list[dict], package_name: str | None = None) -> None:
    """Rebuild the global TF-IDF index from the given reviews."""
    _rag_service.index_reviews(reviews, package_name=package_name)


def query_index(question: str, package_name: str, db_session) -> dict:
    """
    Query the package-scoped index. The index is (re)built from the DB rows
    for the requested package whenever it is empty or currently scoped to a
    different package, so answers and citations always match the package
    being asked about.
    """
    from models import Review  # local import to avoid circular deps

    needs_rebuild = (
        not _rag_service._reviews
        or _rag_service._indexed_package != package_name
    )
    if needs_rebuild:
        rows = db_session.query(Review).filter(
            Review.app_package == package_name
        ).all()
        reviews = [
            {
                "id": r.id,
                "text": r.text,
                "rating": r.rating,
                "app_package": r.app_package,
            }
            for r in rows
        ]
        _rag_service.index_reviews(reviews, package_name=package_name)

    return _rag_service.query(question)
