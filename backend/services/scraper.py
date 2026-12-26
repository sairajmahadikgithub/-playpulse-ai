"""
scraper.py — ScrapeService: fetches reviews from Google Play Store with
              fallback to the bundled sample_reviews.json dataset.
"""
import json
import logging
from pathlib import Path

from services.package_utils import normalize_package

logger = logging.getLogger(__name__)

# Location of the bundled mock dataset
_SAMPLE_PATH = Path(__file__).parent.parent / "data" / "sample_reviews.json"


def _normalize(raw: dict, package_name: str) -> dict:
    """Normalize a raw review dict (live or mock) to the Review model shape."""
    return {
        "id": str(raw.get("id") or raw.get("reviewId") or ""),
        "app_package": package_name,
        "author": raw.get("author") or raw.get("userName") or "",
        "rating": int(raw.get("rating") or raw.get("score") or 0),
        "text": raw.get("text") or raw.get("content") or "",
        "date": str(raw.get("date") or raw.get("at") or ""),
        "language": raw.get("language") or "",
    }


class ScrapeService:
    """Fetches public app reviews; falls back to mock data on any error."""

    last_source = "live"  # updated per fetch: "live" or "demo"

    def fetch_reviews(self, package_name: str, count: int = 200) -> list[dict]:
        """
        Attempt live scrape; on any exception load the sample dataset instead.

        The incoming package string is canonicalized first (Play Store URLs are
        reduced to their ?id= package) so the scraper always receives a valid
        app id — a raw URL makes google_play_scraper fail with HTTP 400.
        Returns a deduplicated list of normalized review dicts.
        """
        package_name = normalize_package(package_name)
        reviews_raw: list[dict] = []
        source = "live"

        try:
            from google_play_scraper import reviews as gps_reviews, Sort

            result, _ = gps_reviews(
                package_name,
                lang="en",
                country="us",
                sort=Sort.NEWEST,
                count=count,
            )
            reviews_raw = result or []
            if not reviews_raw:
                raise ValueError("Empty result from google-play-scraper")
        except Exception as exc:
            logger.warning(
                "Live scrape failed (%s). Falling back to sample dataset.", exc
            )
            source = "demo"
            reviews_raw = self._load_sample()

        # Record the effective source ("live" or "demo") for callers
        self.last_source = source

        # Normalize
        normalized = [_normalize(r, package_name) for r in reviews_raw]

        # Deduplicate by id
        seen: set[str] = set()
        unique: list[dict] = []
        for rev in normalized:
            if rev["id"] and rev["id"] not in seen:
                seen.add(rev["id"])
                unique.append(rev)

        return unique

    def _load_sample(self) -> list[dict]:
        """Load the bundled sample JSON dataset."""
        with open(_SAMPLE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
