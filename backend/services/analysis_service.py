"""
analysis_service.py — Heuristic language detection, sentiment, topic,
                       urgency classification, and spam flagging.
"""
import re
import unicodedata


# Human-readable labels for stored topic buckets (used by chat summaries)
TOPIC_LABELS: dict[str, str] = {
    "crash": "crashes/stability",
    "performance": "performance",
    "pricing_ads": "ads and pricing",
    "ui_ux": "UI and design",
    "feature_request": "feature requests",
    "support": "support responsiveness",
    "general": "general feedback",
}


def topic_label(topic: str | None) -> str:
    """Return a readable label for a stored topic bucket."""
    return TOPIC_LABELS.get(topic or "", topic or "general feedback")


class AnalysisService:
    """Deterministic analysis without external API dependencies."""

    # Topic keyword buckets (checked in order; first match wins)
    _TOPIC_KEYWORDS: dict[str, list[str]] = {
        "crash": [
            "crash", "crashes", "crashed", "crashing", "crashy", "bug", "buggy",
            "freeze", "frozen", "force close", "not opening",
            "black screen", "force stop", "won't open", "wont open",
            "error", "glitch", "stuck",
        ],
        "ui_ux": [
            "ui", "interface", "design", "layout", "ugly", "beautiful",
            "color", "theme", "look", "feel", "navigation",
        ],
        "pricing_ads": [
            "ad", "ads", "advertisement", "price", "paid", "subscription",
            "money", "purchase", "paywall", "fee", "charge",
        ],
        "performance": [
            "slow", "lag", "battery", "ram", "memory", "freeze",
            "hang", "heavy", "drain", "stuttering",
        ],
        "feature_request": [
            "please add", "need", "wish", "would be great",
            "missing feature", "option to", "request", "add a",
        ],
        "support": [
            "support", "customer", "response", "contact",
            "help", "team", "ticket", "replied", "service",
        ],
    }

    # Strong negative override words: a 4-star review containing these -> neutral
    _NEGATIVE_OVERRIDES = {
        "crash", "crashing", "broken", "terrible", "awful", "useless",
        "worst", "unacceptable", "disaster", "scam", "bug", "bugs",
    }

    # Hinglish marker words
    _HINGLISH_MARKERS = {
        "hai", "nahi", "bahut", "acha", "mast", "yaar", "bhai",
        "bilkul", "kaafi", "zabardast", "badhiya", "ekdum", "nahi",
        "karta", "karunga", "accha",
    }

    # -------------------------------------------------------------------
    # Language detection
    # -------------------------------------------------------------------

    def detect_language(self, text: str) -> str:
        """
        Return one of: 'hi', 'mr', 'hinglish', 'en'.
        Priority: Devanagari script > Hinglish markers > English default.
        """
        # Check for Devanagari Unicode block (U+0900–U+097F)
        devanagari_chars = [c for c in text if "\u0900" <= c <= "\u097F"]
        if devanagari_chars:
            # Marathi-specific characters: ळ (U+0933), ऑ (U+0911), ॲ (U+0972)
            marathi_specific = {"\u0933", "\u0911", "\u0972"}
            if any(c in marathi_specific for c in devanagari_chars):
                return "mr"
            return "hi"

        # Check for Hinglish markers (case-insensitive word match)
        words = set(re.findall(r"\b\w+\b", text.lower()))
        if words & self._HINGLISH_MARKERS:
            return "hinglish"

        return "en"

    # -------------------------------------------------------------------
    # Sentiment classification
    # -------------------------------------------------------------------

    def classify_sentiment(self, text: str, rating: int) -> str:
        """
        Primary signal: rating.
        4-5 → positive, 3 → neutral, 1-2 → negative.
        Override: strong negative words in a 4-star review → neutral.
        """
        if rating >= 4:
            text_lower = text.lower()
            words = set(re.findall(r"\b\w+\b", text_lower))
            if words & self._NEGATIVE_OVERRIDES:
                return "neutral"
            return "positive"
        if rating == 3:
            return "neutral"
        return "negative"

    # -------------------------------------------------------------------
    # Topic classification
    # -------------------------------------------------------------------

    def classify_topic(self, text: str) -> str:
        """
        Return the first matching topic bucket keyword or 'general'.
        Uses word-boundary matching to avoid false substring hits
        (e.g. 'ad' inside 'add', 'ui' inside 'quick').
        """
        text_lower = text.lower()
        for topic, keywords in self._TOPIC_KEYWORDS.items():
            for kw in keywords:
                # Escape the keyword and wrap in word boundaries
                pattern = r"\b" + re.escape(kw) + r"\b"
                if re.search(pattern, text_lower):
                    return topic
        return "general"

    # -------------------------------------------------------------------
    # Urgency classification
    # -------------------------------------------------------------------

    def classify_urgency(self, text: str, rating: int) -> str:
        """
        high: rating ≤ 2 AND crash/blocking keyword present.
        medium: rating ≤ 3.
        low: otherwise.
        """
        crash_keywords = {
            "crash", "crashing", "force close", "not opening",
            "black screen", "broken", "freeze", "stuck",
        }
        text_lower = text.lower()
        if rating <= 2 and any(kw in text_lower for kw in crash_keywords):
            return "high"
        if rating <= 3:
            return "medium"
        return "low"

    # -------------------------------------------------------------------
    # Spam detection
    # -------------------------------------------------------------------

    def is_spam(self, text: str) -> bool:
        """
        True if:
        - Fewer than 4 words, OR
        - Repeated character ratio > 0.4 (e.g. 'niceeeeeee'), OR
        - Text is entirely punctuation / emoji with no alphabetic content.
        """
        # Strip and check word count
        words = text.strip().split()
        if len(words) < 4:
            return True

        # Repeated character ratio: count chars that equal the next char
        if len(text) > 1:
            repeat_count = sum(
                1 for i in range(len(text) - 1) if text[i] == text[i + 1]
            )
            if repeat_count / len(text) > 0.4:
                return True

        # All punctuation / emoji — no alphabetic characters
        if not any(c.isalpha() for c in text):
            return True

        return False

    # -------------------------------------------------------------------
    # Convenience: analyse a full review dict
    # -------------------------------------------------------------------

    # -------------------------------------------------------------------
    # Aggregate statistics over review dicts
    # -------------------------------------------------------------------

    def aggregate_stats(self, reviews: list[dict]) -> dict:
        """
        Aggregate review dicts (rating/sentiment/topic/is_spam keys) into
        the stats payload shape consumed by the analysis router and chatbot.
        """
        total = len(reviews)
        by_sentiment: dict[str, int] = {}
        by_topic: dict[str, int] = {}
        by_rating: dict[str, int] = {}
        spam_count = 0
        rating_sum = 0

        for r in reviews:
            s = r.get("sentiment") or "unknown"
            by_sentiment[s] = by_sentiment.get(s, 0) + 1
            t = r.get("topic") or "unknown"
            by_topic[t] = by_topic.get(t, 0) + 1
            key = str(r.get("rating"))
            by_rating[key] = by_rating.get(key, 0) + 1
            rating = r.get("rating") or 0
            rating_sum += int(rating)
            if r.get("is_spam"):
                spam_count += 1

        return {
            "total": total,
            "avg_rating": round(rating_sum / total, 2) if total else 0,
            "by_sentiment": by_sentiment,
            "by_topic": by_topic,
            "by_rating": by_rating,
            "spam_count": spam_count,
        }

    def analyse(self, review: dict) -> dict:
        """Run all classifiers and return a result dict."""
        text = review.get("text", "")
        rating = int(review.get("rating", 3))
        return {
            "review_id": review.get("id"),
            "sentiment": self.classify_sentiment(text, rating),
            "topic": self.classify_topic(text),
            "urgency": self.classify_urgency(text, rating),
            "is_spam": self.is_spam(text),
        }
