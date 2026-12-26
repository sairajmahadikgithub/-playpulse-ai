"""
ai_service.py — AIService: Gemini-backed or heuristic text generation.

COMPLIANCE NOTE: All generated text is DRAFT ONLY.
No code path in this service posts anything to Google Play Store.
The '[Draft — review before posting]' disclaimer is appended to every output.
"""
import logging
import os
import re

logger = logging.getLogger(__name__)

_DRAFT_DISCLAIMER = "[Draft — review before posting]"


class AIService:
    """
    Generates reply drafts, release notes, social posts, and competitor
    summaries. Uses Gemini if GEMINI_API_KEY is set; falls back to
    deterministic heuristic templates.
    """

    _PREFERRED_MODELS = [
        "gemini-3.5-flash-lite",
        "gemini-flash-latest",
        "gemini-2.0-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-1.5-flash",
    ]

    def __init__(self):
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.use_gemini = bool(key)
        self._model = None
        self._model_candidates: list[str] = []
        if self.use_gemini:
            try:
                import google.generativeai as genai

                genai.configure(api_key=key)
                self._genai = genai
                self._model_name = self._pick_model(genai)
                self._model = genai.GenerativeModel(self._model_name)
                self._model_candidates = [m for m in self._PREFERRED_MODELS]
                logger.info("AIService: Gemini mode enabled (model=%s).", self._model_name)
            except Exception as exc:
                logger.warning("Gemini init failed (%s). Using heuristic.", exc)
                self.use_gemini = False
                self._model = None
        else:
            self._model = None
            logger.info("AIService: No GEMINI_API_KEY — heuristic mode.")

    def _pick_model(self, genai) -> str:
        """Return the best generateContent-capable model this key can use."""
        available: dict[str, object] = {}
        try:
            for m in genai.list_models():
                methods = getattr(m, "supported_generation_methods", None) or []
                if "generateContent" in methods:
                    available[m.name.replace("models/", "")] = m
        except Exception as exc:
            logger.warning("Gemini list_models failed (%s). Using preferred order.", exc)
        for name in self._PREFERRED_MODELS:
            if name in available:
                return name
        for name in sorted(available):
            if "flash" in name and "thinking" not in name:
                return name
        return self._PREFERRED_MODELS[-1]

    def _complete(self, prompt: str) -> str:
        """Run generate_content, advancing to another model on per-model failure."""
        assert self._model is not None
        try:
            response = self._model.generate_content(prompt)
            return response.text.strip()
        except Exception as exc:
            logger.warning("Gemini call failed on %s (%s).", self._model_name, exc)
            suggested = re.search(r"models/([A-Za-z0-9.\-]+)", str(exc))
            if suggested:
                name = suggested.group(1)
                if name not in self._model_candidates:
                    self._model_candidates.insert(0, name)
            while self._model_candidates:
                nxt = self._model_candidates.pop(0)
                if nxt == self._model_name:
                    continue
                try:
                    self._model_name = nxt
                    self._model = self._genai.GenerativeModel(nxt)
                    response = self._model.generate_content(prompt)
                    logger.info("Gemini recovered using model=%s.", nxt)
                    return response.text.strip()
                except Exception as exc2:
                    logger.warning("Gemini retry on %s failed (%s).", nxt, exc2)
            raise

    # ------------------------------------------------------------------
    # Reply generation
    # ------------------------------------------------------------------

    def generate_reply(
        self,
        review_text: str,
        language: str = "en",
        style: str = "support",
        sentiment: str = "neutral",
    ) -> str:
        """
        Generate a context-aware reply to a review.
        Returns draft text with disclaimer appended.
        """
        if self.use_gemini:
            try:
                prompt = (
                    f"You are an app support representative. "
                    f"Write a brief, empathetic reply to this user review "
                    f"in language '{language}' with tone '{style}'. "
                    f"Review: \"{review_text}\"\n"
                    f"Keep the reply under 80 words."
                )
                text = self._complete(prompt)
                return f"{text}\n\n{_DRAFT_DISCLAIMER}"
            except Exception as exc:
                logger.warning("Gemini generate_reply failed (%s). Using heuristic.", exc)

        return self._heuristic_reply(style, sentiment) + f"\n\n{_DRAFT_DISCLAIMER}"

    def _heuristic_reply(self, style: str, sentiment: str) -> str:
        templates: dict[tuple[str, str], str] = {
            ("support", "positive"): (
                "Thank you so much for your kind words! We're thrilled to hear "
                "you're enjoying the app. Your feedback motivates our entire team."
            ),
            ("support", "neutral"): (
                "Thank you for your feedback! We appreciate you taking the time "
                "to share your experience. We're constantly working on improvements."
            ),
            ("support", "negative"): (
                "We're sorry to hear about your experience. This is not the standard "
                "we hold ourselves to. Please contact our support team and we'll make "
                "this right as quickly as possible."
            ),
            ("promotional", "positive"): (
                "🎉 Thank you for the amazing review! Spread the word — we're here "
                "to make your experience even better with every update."
            ),
            ("promotional", "neutral"): (
                "Thank you for your honest feedback! Stay tuned — exciting new "
                "features are on the way. We'd love to earn that extra star!"
            ),
            ("promotional", "negative"): (
                "We hear you and we're on it. Our dev team is actively working on "
                "fixes. Try our latest update — we think you'll notice the difference!"
            ),
        }
        key = (style, sentiment)
        return templates.get(
            key,
            templates.get(
                ("support", "neutral"),
                "Thank you for your feedback! We appreciate your review.",
            ),
        )

    # ------------------------------------------------------------------
    # Release notes generation
    # ------------------------------------------------------------------

    def generate_release_notes(self, positive_reviews: list[str]) -> str:
        """
        Generate a 3-bullet 'What's New' string from positive reviews.
        Returns draft text with disclaimer appended.
        """
        if self.use_gemini and positive_reviews:
            try:
                excerpts = "\n".join(f"- {r[:150]}" for r in positive_reviews[:10])
                prompt = (
                    "Based on these positive user reviews, write exactly 3 bullet "
                    "points for a Play Store 'What's New' release notes section. "
                    "Be concise, feature-focused, and exciting.\n\n"
                    f"Reviews:\n{excerpts}"
                )
                text = self._complete(prompt)
                return f"{text}\n\n{_DRAFT_DISCLAIMER}"
            except Exception as exc:
                logger.warning("Gemini release_notes failed (%s). Using heuristic.", exc)

        # Heuristic fallback
        notes = (
            "• Performance improvements and stability fixes across all devices.\n"
            "• Enhanced UI with smoother navigation and better color themes.\n"
            "• New features added based on your valuable feedback."
        )
        return f"{notes}\n\n{_DRAFT_DISCLAIMER}"

    # ------------------------------------------------------------------
    # Social media draft
    # ------------------------------------------------------------------

    def generate_social_draft(self, positive_reviews: list[str]) -> str:
        """
        Return a short promotional social post draft.
        Returns draft text with disclaimer appended.
        """
        if self.use_gemini and positive_reviews:
            try:
                excerpts = "\n".join(f"- {r[:100]}" for r in positive_reviews[:5])
                prompt = (
                    "Write a short, engaging social media post (under 280 characters) "
                    "promoting an app based on these real user quotes:\n\n"
                    f"{excerpts}\n\n"
                    "Include 2-3 relevant emojis."
                )
                text = self._complete(prompt)
                return f"{text}\n\n{_DRAFT_DISCLAIMER}"
            except Exception as exc:
                logger.warning("Gemini social_draft failed (%s). Using heuristic.", exc)

        # Heuristic fallback
        post = (
            "⭐ Our users love us! 'Amazing app — fast, clean, and reliable.' "
            "Join thousands of happy users today. Download now! 🚀📱 #AppOfTheYear"
        )
        return f"{post}\n\n{_DRAFT_DISCLAIMER}"

    # ------------------------------------------------------------------
    # Competitor summary
    # ------------------------------------------------------------------

    def generate_competitor_summary(
        self, pkg_a_stats: dict, pkg_b_stats: dict
    ) -> str:
        """
        Return a plain-English comparison paragraph.
        Returns draft text with disclaimer appended.
        """
        if self.use_gemini:
            try:
                prompt = (
                    "Write a concise 2-paragraph competitive analysis comparing two apps "
                    "based on the following statistics. Highlight strengths and weaknesses.\n\n"
                    f"App A ({pkg_a_stats.get('package', 'App A')}):\n{pkg_a_stats}\n\n"
                    f"App B ({pkg_b_stats.get('package', 'App B')}):\n{pkg_b_stats}"
                )
                text = self._complete(prompt)
                return f"{text}\n\n{_DRAFT_DISCLAIMER}"
            except Exception as exc:
                logger.warning("Gemini competitor_summary failed (%s). Using heuristic.", exc)

        # Heuristic fallback
        a_name = pkg_a_stats.get("package", "App A")
        b_name = pkg_b_stats.get("package", "App B")
        a_avg = pkg_a_stats.get("avg_rating", 0)
        b_avg = pkg_b_stats.get("avg_rating", 0)
        winner = a_name if a_avg >= b_avg else b_name
        summary = (
            f"{a_name} has an average rating of {a_avg:.1f} stars while "
            f"{b_name} averages {b_avg:.1f} stars. "
            f"Based on sentiment analysis, {winner} shows stronger overall user satisfaction. "
            f"Key differentiators include crash frequency, UI quality, and pricing perception. "
            f"Both apps have room for improvement in support responsiveness."
        )
        return f"{summary}\n\n{_DRAFT_DISCLAIMER}"
