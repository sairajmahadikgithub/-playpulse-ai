"""
main.py — PlayPulse AI FastAPI application entry point.

COMPLIANCE: No code path posts reviews, ratings, or replies to Google Play Store.
All generated text is DRAFT ONLY for human review and manual posting.
"""
import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load environment variables from .env if present
load_dotenv()

import database as _db  # noqa: E402 — after load_dotenv
from fastapi import APIRouter, Depends  # noqa: E402
from routers import analysis, chatbot, competitor, ingestion, release_notes, replies  # noqa: E402

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all database tables on startup using the current engine
    # (allows tests to swap the engine before the app starts)
    _db.Base.metadata.create_all(bind=_db.engine)
    yield


app = FastAPI(
    title="PlayPulse AI",
    description=(
        "App Review Intelligence & Promotional Reply Copilot. "
        "All reply/promotional text is DRAFT ONLY — post manually in Play Console."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow local frontend dev servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(ingestion.router)
app.include_router(analysis.router)
app.include_router(replies.router)
app.include_router(competitor.router)
app.include_router(release_notes.router)
app.include_router(chatbot.router)

# GET /api/apps — list ingested packages (canonical route)
apps_router = APIRouter(prefix="/api", tags=["apps"])


@apps_router.get("/apps")
def list_apps(db=Depends(_db.get_db)):
    """Return every package that has been ingested, with review counts."""
    from routers.ingestion import _list_apps

    return _list_apps(db)


app.include_router(apps_router)


@app.get("/health", tags=["health"])
def health_check():
    """Simple health probe."""
    return {"status": "ok", "version": "1.0.0"}
