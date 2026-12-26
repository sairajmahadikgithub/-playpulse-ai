"""
test_chat_quality.py — Quality tests for the 'Ask Your Reviews' chatbot.

Reuses the in-memory DB patching and TestClient already set up by
tests.test_api so all chat tests run against the same isolated app.
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_api import DEMO_PACKAGE, client  # noqa: E402


def _ingest_demo():
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )


def _chat(question: str) -> dict:
    response = client.post(
        "/api/chat/query",
        json={"question": question, "package_name": DEMO_PACKAGE},
    )
    assert response.status_code == 200
    return response.json()


def test_chat_average_rating_answered_from_stats():
    _ingest_demo()
    stats_resp = client.get(
        "/api/stats", params={"package_name": DEMO_PACKAGE}
    )
    avg = stats_resp.json()["avg_rating"]

    data = _chat("What is the average rating?")
    assert "answer" in data and isinstance(data["answer"], str)
    assert str(avg) in data["answer"], data["answer"]
    assert "not enough review evidence" not in data["answer"].lower()
    assert isinstance(data["citations"], list)


def test_chat_greeting_returns_capability_answer():
    _ingest_demo()
    data = _chat("hello")
    answer = data["answer"].lower()
    assert "reviews" in answer
    assert "not enough review evidence" not in answer
    assert data["citations"] == []


def test_chat_crash_question_retrieves_crash_evidence():
    _ingest_demo()
    data = _chat("Does the app crash?")
    citations = data.get("citations", [])
    assert citations, data["answer"]
    crashish = re.compile(
        r"crash|freeze|frozen|bug|error|close|black screen|broken", re.I
    )
    assert any(
        crashish.search(str(c.get("snippet", ""))) for c in citations
    ), [c.get("snippet") for c in citations]


def test_chat_unrelated_question_still_abstains():
    _ingest_demo()
    data = _chat("Who won the election last year?")
    assert "enough review evidence" in data["answer"].lower()
    assert data["citations"] == []


def test_chat_complaint_answer_synthesizes_topics():
    _ingest_demo()
    data = _chat("What do users complain about?")
    answer = data["answer"]
    assert isinstance(answer, str) and len(answer) > 40
    # The synthesized answer must mention at least one known topic theme
    themes = ("ads", "pricing", "crash", "performance", "support", "ui", "design")
    assert any(t in answer.lower() for t in themes), answer
