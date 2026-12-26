"""
chat_service.py — Intent routing + answer orchestration for 'Ask Your Reviews'.

Pipeline per question:
  1. greetings/small talk      -> capability intro, zero citations
  2. aggregate/stats questions -> answer from stored package stats
  3. everything else           -> topic-aware retrieval (rag_service) and
                                  synthesized answer with citations
Abstention is kept only for questions with no evidence and no stats angle.

COMPLIANCE: this service only READS stored reviews; it never writes to
Google Play Store.
"""
import logging

from services.analysis_service import AnalysisService, topic_label
from services.ai_service import AIService
from services.package_utils import normalize_package
from services.rag_service import query_index, question_topic

_ABSTAIN_ANSWER = "I do not have enough review evidence to answer that."

_CAPABILITY_ANSWER = (
    "Hi! I'm the review assistant for this app — I answer questions using only the "
    "reviews stored here. Try asking: \"What do users complain about?\", "
    "\"What is the average rating?\", \"Does the app crash?\", "
    "\"Are there too many ads?\", or \"What do users like about the app?\""
)

# Questions that are pure small talk / meta about the assistant itself.
_GREETING_PREFIXES = (
    "hello", "hii", "hi", "hey", "heyy", "yo", "namaste", "hiya",
    "thanks", "thank you", "thankyou", "thx", "good morning",
    "good afternoon", "good evening", "good night",
)
_GREETING_PHRASES = (
    "what can you do", "who are you", "help me", "can you help",
    "what can i ask",
)

# Keywords that mark a question answerable from aggregate stats.
_STATS_KEYWORDS = (
    "rating", "average", "avg", "stars", "how many", "how much",
    "sentiment", "breakdown", "percentage", "percent", "total", "count",
    "spam", "topic", "topics", "overview", "summary", "summarize",
    "complaint", "complaints", "complain", "problem", "problems",
    "issue", "issues", "recommend", "should i download", "worth",
    "like about", "likes", "love about", "loves", "positive", "praise",
    "opinion", "overall",
)

_analyser = AnalysisService()
_ai = AIService()


def _is_greeting(question: str) -> bool:
    q = question.strip().lower()
    if not q:
        return True
    words = q.split()
    if len(words) <= 6:
        for prefix in _GREETING_PREFIXES:
            if q == prefix or q.startswith(prefix + " ") or q.startswith(prefix + "!"):
                return True
    for phrase in _GREETING_PHRASES:
        if phrase in q:
            return True
    return False


def _is_stats_question(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in _STATS_KEYWORDS)


def _build_chat_stats(package_name: str, reviews: list[dict]) -> dict:
    """Aggregate stats plus per-sentiment topic counts for chat answers."""
    agg = _analyser.aggregate_stats(reviews)
    negative_topics: dict[str, int] = {}
    positive_topics: dict[str, int] = {}
    for r in reviews:
        label = topic_label(r.get("topic"))
        if r.get("sentiment") == "negative":
            negative_topics[label] = negative_topics.get(label, 0) + 1
        elif r.get("sentiment") == "positive":
            positive_topics[label] = positive_topics.get(label, 0) + 1
    negative_topics = dict(
        sorted(negative_topics.items(), key=lambda kv: -kv[1])
    )
    positive_topics = dict(
        sorted(positive_topics.items(), key=lambda kv: -kv[1])
    )
    return {
        "package_name": package_name,
        "total_reviews": agg["total"],
        "avg_rating": agg["avg_rating"],
        "sentiment_breakdown": agg["by_sentiment"],
        "topic_breakdown": agg["by_topic"],
        "negative_topics": negative_topics,
        "positive_topics": positive_topics,
        "spam_count": agg["spam_count"],
    }


def answer_question(question: str, package_name: str, db_session) -> dict:
    """
    Return {'answer': str, 'citations': list} for a chat question about the
    reviews stored for one package.
    """
    pkg = normalize_package(package_name)
    question = (question or "").strip()
    language = _analyser.detect_language(question)

    if _is_greeting(question):
        return {"answer": _CAPABILITY_ANSWER, "citations": []}

    from models import Review  # local import to avoid circular deps

    rows = (
        db_session.query(Review)
        .filter(Review.app_package == pkg)
        .all()
    )

    if _is_stats_question(question):
        if not rows:
            return {"answer": _ABSTAIN_ANSWER, "citations": []}
        stats = _build_chat_stats(
            pkg,
            [
                {
                    "rating": r.rating,
                    "sentiment": r.sentiment,
                    "topic": r.topic,
                    "is_spam": bool(r.is_spam),
                }
                for r in rows
            ],
        )
        answer = _ai.generate_chat_answer(
            question, citations=[], stats=stats, language=language
        )
        return {"answer": answer, "citations": []}

    result = query_index(question=question, package_name=pkg, db_session=db_session)
    citations = result.get("citations", [])
    if not citations:
        return {"answer": _ABSTAIN_ANSWER, "citations": []}

    answer = _ai.generate_chat_answer(
        question, citations=citations, stats=None, language=language,
        topic=question_topic(question),
    )
    return {"answer": answer, "citations": citations}
