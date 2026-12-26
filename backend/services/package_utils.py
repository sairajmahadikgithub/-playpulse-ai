"""
package_utils.py — Canonical package-name resolution.

Every router normalizes incoming package strings through normalize_package()
so that ingestion, stats/reviews/alerts, chat, replies, release notes, and
competitor comparison always resolve to the SAME stored key.
"""
import re

# Play Store URL patterns, e.g.
# https://play.google.com/store/apps/details?id=com.whatsapp&hl=en
_ID_PARAM_RE = re.compile(r"[?&]id=([A-Za-z0-9_.]+)")

# A plausible package name: segments of letters/digits/underscore joined by dots
_PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$")


def normalize_package(raw: str | None) -> str:
    """
    Return the canonical package name for the given raw user input.

    Handles:
      - surrounding whitespace / quotes
      - full Play Store URLs (extracts the ?id= parameter)
      - plain package names (com.whatsapp)

    Anything that cannot be reduced to a package-shaped string is returned
    trimmed as-is, so lookups simply find no data (200 + empty payload)
    instead of raising or silently matching a different app.
    """
    if not raw:
        return ""

    text = str(raw).strip().strip('"').strip("'").strip()

    # Play Store URL -> package name from the id query parameter
    id_match = _ID_PARAM_RE.search(text)
    if id_match:
        return id_match.group(1)

    return text


def is_plausible_package(raw: str | None) -> bool:
    """True if the input looks like a package name (after URL extraction)."""
    return bool(_PACKAGE_RE.match(normalize_package(raw) or ""))
