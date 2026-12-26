"""
_chat_probe_inproc.py — In-process chat probe (no server restart needed).

Runs the ten standard probe questions through TestClient against the real
backend app/database (read-only queries for chat and stats). Usage:
    python _chat_probe_inproc.py [package_name]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402

PKG = sys.argv[1] if len(sys.argv) > 1 else "com.CircleGames.TidyRoom"

QUESTIONS = [
    "What do users complain about?",
    "How is the app performance?",
    "Does the app crash?",
    "Are there too many ads?",
    "What do users like about the app?",
    "Should I download this app?",
    "What is the average rating?",
    "What features are users asking for?",
    "Is the app good for kids?",
    "hello",
]

with TestClient(app) as client:
    stats = client.get("/api/stats", params={"package_name": PKG}).json()
    print(f"package: {PKG} | stored reviews: {stats.get('total_reviews')}")
    for q in QUESTIONS:
        r = client.post("/api/chat/query", json={"question": q, "package_name": PKG})
        if r.status_code != 200:
            print(f"Q: {q}\n  HTTP {r.status_code} :: {r.text[:160]}")
            continue
        d = r.json()
        ans = str(d.get("answer", ""))[:400].replace("\n", " ")
        cits = d.get("citations", [])
        print(f"Q: {q}\n  A: {ans}\n  citations: {len(cits) if isinstance(cits, list) else cits}")
