"""
ai_service.py — AIService: Gemini-backed or heuristic text generation.

COMPLIANCE NOTE: All generated text is DRAFT ONLY.
No code path in this service posts anything to Google Play Store.
The '[Draft — review before posting]' disclaimer is appended to every output.
"""
import logging
import os

logger = logging.getLogger(__name__)

_DRAFT_DISCLAIMER = "[Draft — review before posting]"


class AIService:
    """
    Generates reply drafts, release notes, social posts, and competitor
    summaries. Uses Gemini if GEMINI_API_KEY is set; falls back to
    deterministic heuristic templates.
    """

    def __init__(self):
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.use_gemini = bool(key)
        if self.use_gemini:
            try:
                import google.generativeai as genai

                genai.configure(api_key=key)
                self._model = genai.GenerativeModel("gemini-1.5-flash")
                logger.info("AIService: Gemini mode enabled.")
            except Exception as exc:
                logger.warning("Gemini init failed (%s). Using heuristic.", exc)
                self.use_gemini = False
                self._model = None
        else:
            self._model = None
            logger.info("AIService: No GEMINI_API_KEY — heuristic mode.")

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
                response = self._model.generate_content(prompt)
                text = response.text.strip()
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
                response = self._model.generate_content(prompt)
                text = response.text.strip()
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
                response = self._model.generate_content(prompt)
                text = response.text.strip()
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
                response = self._model.generate_content(prompt)
                text = response.text.strip()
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
