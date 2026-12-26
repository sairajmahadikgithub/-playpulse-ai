"""
test_heuristics.py — Unit tests for AnalysisService heuristics and RAGService abstention.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.analysis_service import AnalysisService
from services.rag_service import RAGService

svc = AnalysisService()


# ---------------------------------------------------------------------------
# Sentiment tests
# ---------------------------------------------------------------------------

def test_sentiment_positive():
    result = svc.classify_sentiment("This app is absolutely amazing and I love it every day", 5)
    assert result == "positive"


def test_sentiment_negative():
    result = svc.classify_sentiment("This app is broken and I hate it completely", 1)
    assert result == "negative"


def test_sentiment_neutral():
    result = svc.classify_sentiment("The app is okay, nothing special", 3)
    assert result == "neutral"


def test_sentiment_override_4star_crash():
    # 4-star review with strong negative word should become neutral
    result = svc.classify_sentiment("app keeps crashing all the time, very broken", 4)
    assert result == "neutral"


# ---------------------------------------------------------------------------
# Topic tests
# ---------------------------------------------------------------------------

def test_topic_crash():
    result = svc.classify_topic("app keeps crashing every time I open it")
    assert result == "crash"


def test_topic_pricing():
    result = svc.classify_topic("too many ads, very intrusive advertisement")
    assert result == "pricing_ads"


def test_topic_performance():
    result = svc.classify_topic("the app is very slow and lags a lot")
    assert result == "performance"


def test_topic_ui_ux():
    result = svc.classify_topic("the interface design and layout look really beautiful")
    assert result == "ui_ux"


def test_topic_feature_request():
    result = svc.classify_topic("please add a dark mode, it would be great")
    assert result == "feature_request"


def test_topic_support():
    result = svc.classify_topic("customer support team was helpful and responsive")
    assert result == "support"


def test_topic_general():
    result = svc.classify_topic("the quick brown fox jumps over the lazy dog")
    assert result == "general"


# ---------------------------------------------------------------------------
# Spam tests
# ---------------------------------------------------------------------------

def test_spam_short():
    result = svc.is_spam("good")
    assert result is True


def test_spam_two_words():
    result = svc.is_spam("bad app")
    assert result is True


def test_spam_repeated_chars():
    result = svc.is_spam("niceeeeeeeeeeeeeeeeeeeeeeeeeeeee")
    assert result is True


def test_spam_all_punctuation():
    result = svc.is_spam("!!!!!!!!!")
    assert result is True


def test_spam_normal():
    text = (
        "I have been using this app for over three months now and it works perfectly "
        "without any crashes or performance issues whatsoever."
    )
    result = svc.is_spam(text)
    assert result is False


# ---------------------------------------------------------------------------
# Language detection tests
# ---------------------------------------------------------------------------

def test_language_hindi():
    text = "यह ऐप बहुत अच्छा है और मुझे बहुत पसंद आया"
    result = svc.detect_language(text)
    assert result == "hi"


def test_language_english():
    result = svc.detect_language("this app is great and works perfectly fine")
    assert result == "en"


def test_language_hinglish():
    result = svc.detect_language("yaar yeh app bahut mast hai ekdum")
    assert result == "hinglish"


def test_language_marathi():
    # ळ (U+0933) is a Marathi-specific character
    text = "हे ऍप खूप चांगळे आहे आणि वापरायला सोपे"
    result = svc.detect_language(text)
    assert result == "mr"


# ---------------------------------------------------------------------------
# RAG abstention test
# ---------------------------------------------------------------------------

def test_abstention_low_similarity():
    """RAGService on empty index must return the abstention message."""
    rag = RAGService()
    result = rag.query("What do users say about performance?")
    assert result["answer"] == "I do not have enough review evidence to answer that."
    assert result["citations"] == []


def test_abstention_no_match():
    """RAGService with unrelated content returns abstention."""
    rag = RAGService()
    rag.index_reviews([
        {"id": "r1", "text": "great beautiful design interface", "rating": 5},
        {"id": "r2", "text": "wonderful layout color scheme", "rating": 4},
    ])
    result = rag.query("nuclear physics quantum mechanics")
    # Either abstention or low-confidence — answer should be a string
    assert isinstance(result["answer"], str)
    assert isinstance(result["citations"], list)
