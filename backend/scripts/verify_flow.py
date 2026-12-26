"""One-off HTTP verification of the fixed ingest -> stats/reviews/alerts/chat flow.

Usage: python scripts/verify_flow.py [base_url]
Defaults to http://localhost:8000
"""
import os
import sys

import httpx

BASE = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.environ.get("PLAYPULSE_BASE", "http://localhost:8000")
)
URL_PACKAGE_INPUT = (
    "https://play.google.com/store/apps/details?id=com.CircleGames.TidyRoom&pli=1"
)

checks: list[str] = []


def jget(r):
    try:
        return r.json()
    except Exception:
        return {"raw": r.text[:400]}


with httpx.Client(base_url=BASE, timeout=300.0, follow_redirects=False) as c:
    r = c.post("/api/ingest", json={"package_name": "com.demo.playpulse", "use_demo": True})
    demo = jget(r)
    checks.append(
        f"POST /api/ingest (demo) -> {r.status_code} redirects={len(r.history)} body={demo}"
    )

    for path in ("/api/stats", "/api/reviews", "/api/alerts"):
        r = c.get(path, params={"package_name": demo.get("package_name", "")})
        body = jget(r)
        if path == "/api/stats":
            populated = body.get("total", 0) > 0
        elif path == "/api/reviews":
            populated = body.get("total", 0) > 0 and len(body.get("reviews", [])) > 0
        else:
            populated = isinstance(body.get("spike_detected"), bool)
        checks.append(
            f"GET {path} (demo pkg) -> {r.status_code} populated={populated} "
            f"total={body.get('total', body.get('total_reviews'))}"
        )

    r = c.post(
        "/api/chat/query",
        json={
            "question": "What do users say about performance?",
            "package_name": demo.get("package_name", ""),
        },
    )
    cb = jget(r)
    checks.append(
        f"POST /api/chat/query (demo pkg) -> {r.status_code} "
        f"answer_len={len(cb.get('answer', ''))} citations={len(cb.get('citations', []))}"
    )

    r = c.get("/api/stats", params={"package_name": "com.nothing.here"})
    checks.append(f"GET /api/stats (unknown pkg) -> {r.status_code} body={jget(r)}")

    r = c.get("/api/apps")
    checks.append(f"GET /api/apps -> {r.status_code} body={jget(r)}")

    r = c.post("/api/ingest", json={"package_name": URL_PACKAGE_INPUT, "use_demo": False})
    body = jget(r)
    checks.append(
        f"POST /api/ingest (full URL) -> {r.status_code} redirects={len(r.history)} "
        f"package={body.get('package_name')} source={body.get('source')} "
        f"stored={body.get('stored')}"
    )
    live_pkg = body.get("package_name") or ""

    if live_pkg:
        for path in ("/api/stats", "/api/reviews", "/api/alerts"):
            r = c.get(path, params={"package_name": live_pkg})
            body2 = jget(r)
            total = body2.get("total", body2.get("total_reviews"))
            checks.append(f"GET {path} ({live_pkg}) -> {r.status_code} total={total}")

print("\n".join(checks))
