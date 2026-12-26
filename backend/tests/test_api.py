"""
test_api.py — Smoke tests for PlayPulse AI API endpoints.

Uses FastAPI TestClient backed by an in-memory SQLite database so tests
are fully isolated and do not touch the production playpulse.db.
"""
import os
import sys

import pytest

# Ensure backend/ is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("APP_ENV", "test")

# ---------------------------------------------------------------------------
# Patch the database module BEFORE importing anything that uses it.
# Use StaticPool so all connections share the same in-memory database.
# ---------------------------------------------------------------------------
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database as _db_module

_test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
_TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_test_engine)

# Replace engine and session factory so every downstream import sees the
# in-memory engine.
_db_module.engine = _test_engine
_db_module.SessionLocal = _TestSessionLocal

# Now import the app — lifespan will call create_all with our patched engine
from fastapi.testclient import TestClient
from database import Base, get_db
from main import app

# Ensure tables exist in the in-memory DB (lifespan runs inside the client context)
Base.metadata.create_all(bind=_test_engine)


def override_get_db():
    db = _TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

# Use raise_server_exceptions=True (default) so errors surface clearly
client = TestClient(app, raise_server_exceptions=True)

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

DEMO_PACKAGE = "com.example.demo"


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_ingest_demo():
    response = client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["stored"] > 0
    assert data["package"] == DEMO_PACKAGE


def test_get_reviews_after_ingest():
    # Ensure demo data is ingested
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    response = client.get(f"/api/analysis/reviews/{DEMO_PACKAGE}")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_get_stats():
    # Ensure demo data is ingested
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    response = client.get(f"/api/analysis/stats/{DEMO_PACKAGE}")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    assert "by_sentiment" in data
    assert "by_rating" in data


def test_alerts_endpoint():
    # Ensure demo data is ingested
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    response = client.get(f"/api/analysis/alerts/{DEMO_PACKAGE}")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["spike_detected"], bool)
    assert "one_two_star_count" in data
    assert "crash_mentions" in data


def test_generate_reply():
    # Ingest demo data first
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    # Get a valid review_id
    reviews_resp = client.get(f"/api/analysis/reviews/{DEMO_PACKAGE}")
    reviews = reviews_resp.json()
    assert len(reviews) > 0
    review_id = reviews[0]["id"]

    response = client.post(
        "/api/replies/generate",
        json={"review_id": review_id, "language": "en", "style": "support"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "reply_text" in data
    assert len(data["reply_text"]) > 0
    # Must include the draft disclaimer
    assert "[Draft" in data["reply_text"]


def test_chat():
    # Ingest demo data first
    client.post(
        "/api/ingest/",
        json={"package_name": DEMO_PACKAGE, "use_demo": True},
    )
    response = client.post(
        "/api/chat/",
        json={
            "question": "What do users say about performance?",
            "package_name": DEMO_PACKAGE,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert isinstance(data["answer"], str)
    assert len(data["answer"]) > 0
