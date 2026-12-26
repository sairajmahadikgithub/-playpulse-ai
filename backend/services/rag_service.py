"""
rag_service.py — TF-IDF based retrieval-augmented generation service.

Provides semantic search over stored reviews using sklearn TfidfVectorizer
and cosine similarity, combined with topic-synonym expansion and the stored
topic classification so topic questions (crashes, ads, performance, ...)
retrieve the right reviews. Falls back to abstention when evidence is thin.
"""
import logging
import re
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
_MIN_SCORE = 0.15

# Topic synonym expansions used to enrich a question before retrieval.
# Keys map onto the stored Review.topic buckets.
_TOPIC_SYNONYMS: dict[str, list[str]] = {
    "crash": [
        "crash", "crashes", "crashy", "bug", "buggy", "freeze", "frozen",
        "close", "closes", "error", "force close", "black screen",
        "not opening", "broken", "unstable", "stability", "restart",
    ],
    "performance": [
        "slow", "lag", "laggy", "fast", "performance", "loading",
        "loading time", "speed", "battery", "memory", "ram", "hang",
    ],
    "pricing_ads": [
        "ad", "ads", "advertise", "advertisement", "commercial", "pay",
        "price", "expensive", "subscription", "purchase", "paid", "money",
    ],
    "ui_ux": [
        "ui", "design", "interface", "layout", "navigation", "theme",
        "look", "usability", "cluttered",
    ],
    "feature_request": [
        "feature", "request", "wish", "add", "option", "dark mode",
        "missing", "would be great", "please add", "want", "asking for",
        "suggest", "suggestion", "improvement", "new feature",
    ],
    "support": [
        "support", "help", "respond", "refund", "email", "contact",
        "customer service", "reply", "response",
    ],
}


def _contains_phrase(text_lower: str, phrase: str) -> bool:
    """Boundary-safe containment check tolerant of common word suffixes."""
    pattern = r"\b" + re.escape(phrase) + r"(?:s|es|ed|d|ing)?\b"
    return re.search(pattern, text_lower) is not None


def question_topic(question: str) -> str | None:
    """Public helper: detected topic bucket for a chat question, if any."""
    topic, _ = detect_question_topic(question)
    return topic


def detect_question_topic(question: str) -> tuple[str | None, list[str]]:
    """
    Return (topic, matched_keywords) for the question, or (None, []).
    A topic wins when any of its expansion keywords appears in the question.
    """
    q_lower = question.lower()
    best: tuple[str, list[str]] | None = None
    best_hits = 0
    for topic, keywords in _TOPIC_SYNONYMS.items():
        hits = [kw for kw in keywords if _contains_phrase(q_lower, kw)]
        if len(hits) > best_hits:
            best, best_hits = (topic, hits), len(hits)
    return best if best else (None, [])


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
        Return the top_k review citations relevant to the question.

        Scoring combines TF-IDF cosine similarity (computed against the
        synonym-enriched question) with topic-keyword overlap and a bonus
        when the stored review topic matches the detected question topic.
        Abstains if the best combined score is below the threshold or the
        index is empty.
        """
        if self._vectorizer is None or self._matrix is None or not self._reviews:
            return _ABSTAIN_RESPONSE

        topic, matched_keywords = detect_question_topic(question)
        keywords: list[str] = _TOPIC_SYNONYMS.get(topic or "", [])

        # Topic-aware question enrichment: append the topic's synonyms so
        # TF-IDF picks up reviews phrased differently from the question.
        expanded_question = question
        if keywords:
            expanded_question = question + " " + " ".join(keywords)

        q_vec = self._vectorizer.transform([expanded_question])
        sims = cosine_similarity(q_vec, self._matrix).flatten()

        scores = np.zeros(len(self._reviews), dtype=float)
        for idx, rev in enumerate(self._reviews):
            score = float(sims[idx])
            text_lower = str(rev.get("text", "")).lower()
            if matched_keywords:
                distinct_hits = sum(
                    1 for kw in keywords if kw.lower() in text_lower
                )
                overlap = min(
                    1.0, distinct_hits / max(1, len(matched_keywords))
                )
                score += 0.6 * overlap
            if topic and rev.get("topic") == topic:
                score += 0.35
            scores[idx] = score

        if scores.max() < _MIN_SCORE:
            return _ABSTAIN_RESPONSE

        top_indices = np.argsort(scores)[::-1][:top_k]
        citations = []
        for idx in top_indices:
            if scores[idx] < _MIN_SCORE:
                break
            rev = self._reviews[idx]
            citations.append(
                {
                    "review_id": rev.get("id", ""),
                    "snippet": rev.get("text", "")[:160],
                    "score": float(round(scores[idx], 4)),
                    "rating": rev.get("rating"),
                    "date": rev.get("date"),
                    "topic": rev.get("topic"),
                    "sentiment": rev.get("sentiment"),
                }
            )

        if not citations:
            return _ABSTAIN_RESPONSE

        return {"answer": "", "citations": citations}


# ---------------------------------------------------------------------------
# Module-level singleton and helper functions used by routers
# ---------------------------------------------------------------------------

_rag_service = RAGService()


def rebuild_index(reviews: list[dict], package_name: str | None = None) -> None:
    """Rebuild the global TF-IDF index from the given reviews."""
    _rag_service.index_reviews(reviews, package_name=package_name)


def _review_row_to_dict(r) -> dict:
    """Map a Review ORM row to the enriched dict shape used by the index."""
    return {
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
        reviews = [_review_row_to_dict(r) for r in rows]
        _rag_service.index_reviews(reviews, package_name=package_name)

    return _rag_service.query(question)
