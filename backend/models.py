"""
models.py — SQLAlchemy ORM models for PlayPulse AI.
"""
from sqlalchemy import Boolean, Column, Integer, String, Text

from database import Base


class Review(Base):
    """Stores individual app reviews with analysis metadata."""

    __tablename__ = "reviews"

    id = Column(String, primary_key=True, index=True)
    app_package = Column(String, index=True, nullable=False)
    author = Column(String, nullable=True)
    rating = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    date = Column(String, nullable=True)
    language = Column(String, nullable=True)

    # Analysis fields (populated after ingestion)
    sentiment = Column(String, nullable=True)
    topic = Column(String, nullable=True)
    urgency = Column(String, nullable=True)
    is_spam = Column(Boolean, default=False)

    # Reply copilot fields
    reply_text = Column(Text, nullable=True)
    reply_status = Column(String, default="none")


class AppMeta(Base):
    """Tracks per-app ingestion metadata."""

    __tablename__ = "app_meta"

    package_name = Column(String, primary_key=True)
    last_fetched = Column(String, nullable=True)
    total_reviews = Column(Integer, default=0)
