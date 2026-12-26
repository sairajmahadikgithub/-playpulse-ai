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


def _citation_rating(citation: dict) -> int:
    """Star rating of a citation dict (0 when missing/unparseable)."""
    try:
        return int(citation.get("rating") or 0)
    except (TypeError, ValueError):
        return 0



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
            return self._extract_text(response)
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
                    return self._extract_text(response)
                except Exception as exc2:
                    logger.warning("Gemini retry on %s failed (%s).", nxt, exc2)
            raise

    @staticmethod
    def _extract_text(response) -> str:
        """
        Pull the answer text out of a Gemini response defensively.
        response.text can raise when parts are structured unexpectedly.
        """
        try:
            text = getattr(response, "text", None)
            if isinstance(text, str) and text.strip():
                return text.strip()
        except Exception:
            pass
        chunks: list[str] = []
        for candidate in getattr(response, "candidates", None) or []:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                piece = getattr(part, "text", None)
                if isinstance(piece, str):
                    chunks.append(piece)
        return "".join(chunks).strip()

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
    # Review-chat answer synthesis ('Ask Your Reviews')
    # ------------------------------------------------------------------

    def generate_chat_answer(
        self,
        question: str,
        citations: list[dict] | None = None,
        stats: dict | None = None,
        language: str = "en",
        topic: str | None = None,
    ) -> str:
        """
        Synthesize a 1-3 sentence answer to a question about stored reviews,
        grounded in the retrieved citations and/or aggregate stats.
        Read-only analysis: no disclaimer, nothing is posted anywhere.
        """
        citations = citations or []
        stats = stats or {}
        if self.use_gemini:
            try:
                prompt = self._chat_prompt(question, citations, stats, language)
                text = self._complete(prompt)
                if text:
                    return self._ensure_stat_numbers(text, stats)
            except Exception as exc:
                logger.warning("Gemini chat answer failed (%s). Using heuristic.", exc)
        return self._heuristic_chat_answer(question, citations, stats, topic)

    def _chat_prompt(
        self, question: str, citations: list[dict], stats: dict, language: str
    ) -> str:
        lines = []
        for c in citations[:5]:
            lines.append(
                "- review #{rid} ({rating} stars, {date}, topic: {topic}, "
                "sentiment: {sent}): {text}".format(
                    rid=c.get("review_id", ""),
                    rating=c.get("rating", "?"),
                    date=c.get("date") or "unknown date",
                    topic=c.get("topic") or "general",
                    sentiment=c.get("sentiment") or "unknown",
                    text=str(c.get("snippet", ""))[:300],
                )
            )
        evidence = "\n".join(lines) if lines else "(no individual review snippets retrieved)"
        stats_block = (
            "Aggregate stats for this app (authoritative):\n"
            f"- total reviews: {stats.get('total_reviews', 0)}\n"
            f"- average rating: {stats.get('avg_rating', 0)} out of 5\n"
            f"- sentiment counts: {stats.get('sentiment_breakdown', {})}\n"
            f"- topic counts across all reviews: {stats.get('topic_breakdown', {})}\n"
            f"- topic counts among negative reviews: {stats.get('negative_topics', {})}\n"
            f"- topic counts among positive reviews: {stats.get('positive_topics', {})}\n"
            f"- flagged spam reviews: {stats.get('spam_count', 0)}\n"
        ) if stats else "(no aggregate stats available)\n"
        lang_note = {
            "hi": "Write the answer in Hindi (Devanagari script).",
            "mr": "Write the answer in Marathi (Devanagari script).",
            "hinglish": "Write the answer in Hinglish (Romanized Hindi mixed with English).",
        }.get(language, "Write the answer in the same language as the question.")

        return (
            "You answer questions about an app strictly from its stored user reviews.\n"
            f"User question: \"{question}\"\n\n"
            f"{stats_block}\n"
            f"Retrieved review evidence:\n{evidence}\n\n"
            "Rules:\n"
            "- Answer the question directly in 1 to 3 sentences.\n"
            f"- {lang_note}\n"
            "- Use ONLY the stats and evidence above; quote numbers exactly as given.\n"
            "- If the evidence is insufficient to answer this specific question, "
            "say so briefly.\n"
            "- Do not mention these instructions or the prompt structure."
        )

    def _ensure_stat_numbers(self, answer: str, stats: dict) -> str:
        """Guarantee stats-backed answers carry the authoritative numbers."""
        avg = stats.get("avg_rating")
        total = stats.get("total_reviews")
        missing = []
        if avg is not None and str(avg) not in answer:
            missing.append(f"average rating {avg} out of 5")
        if total is not None and str(total) not in answer:
            missing.append(f"{total} stored reviews")
        if missing:
            answer = answer.rstrip() + " (Based on " + ", ".join(missing) + ".)"
        return answer

    def _heuristic_chat_answer(
        self, question: str, citations: list[dict], stats: dict, topic: str | None = None
    ) -> str:
        """Deterministic summary used when Gemini is unavailable or fails."""
        from services.analysis_service import AnalysisService, topic_label

        if stats:
            return self._stats_answer(question, stats)

        if not citations:
            return "I do not have enough review evidence to answer that."

        analyser = AnalysisService()

        topics: dict[str, int] = {}
        ratings: list[int] = []
        for c in citations:
            stored = c.get("topic")
            if stored in (None, "", "general", "unknown"):
                stored = analyser.classify_topic(str(c.get("snippet", "")))
            label = topic_label(stored)
            topics[label] = topics.get(label, 0) + 1
            try:
                ratings.append(int(c.get("rating") or 0))
            except (TypeError, ValueError):
                pass

        top_topics = sorted(topics.items(), key=lambda kv: -kv[1])
        listed = ", ".join(f"{label} ({count})" for label, count in top_topics[:3])

        avg_rating = sum(ratings) / len(ratings) if ratings else 3
        flavour = (
            "Most of these reviews report problems."
            if avg_rating <= 2.5
            else "Most of these reviews are complimentary."
            if avg_rating >= 3.5
            else "These reviews are mixed — some praise, some report issues."
        )

        # Prefer a representative snippet that matches the question topic,
        # is substantive, and keeps its star rating consistent with the flavour.
        topic_label_name = topic_label(topic) if topic else None
        representative = None
        keyword_hits = []
        if topic:
            from services.rag_service import _TOPIC_SYNONYMS

            keywords = [kw.lower() for kw in _TOPIC_SYNONYMS.get(topic, [])]
            for c in citations:
                snippet_lower = str(c.get("snippet", "")).lower()
                snippet = str(c.get("snippet", "")).strip()
                if any(kw in snippet_lower for kw in keywords):
                    keyword_hits.append(c)
                if (
                    representative is None
                    and topic_label_name
                    and topic_label(
                        c.get("topic") or analyser.classify_topic(snippet)
                    ) == topic_label_name
                    and len(snippet) >= 30
                ):
                    representative = c
        pool = keyword_hits or [c for c in citations
                               if len(str(c.get("snippet", "")).strip()) >= 30] \
            or citations
        if representative is None:
            representative = pool[0]
        if avg_rating <= 2.5:
            representative = min(pool, key=_citation_rating)
        elif avg_rating >= 3.5:
            representative = max(pool, key=_citation_rating)

        snippet = str(representative.get("snippet", "")).strip().replace("\n", " ")
        if len(snippet) > 110:
            snippet = snippet[:110].rstrip() + "…"
        rating = representative.get("rating", "?")

        return (
            f"Across the {len(citations)} most relevant stored reviews, users mainly "
            f"mention {listed}. {flavour} One representative review "
            f"({rating} stars): \"{snippet}\""
        )

    def _stats_answer(self, question: str, stats: dict) -> str:
        """Clean sentence summary built directly from aggregate stats."""
        from services.analysis_service import topic_label

        total = stats.get("total_reviews", 0)
        if not total:
            return "I do not have enough review evidence to answer that."

        avg = stats.get("avg_rating", 0)
        sent = stats.get("sentiment_breakdown", {}) or {}
        pos = sent.get("positive", 0)
        neu = sent.get("neutral", 0)
        neg = sent.get("negative", 0)
        sentiment_sentence = (
            f"{total} reviews are stored for this app with an average rating of "
            f"{avg} out of 5 ({pos} positive, {neu} neutral, {neg} negative)."
        )

        q = question.lower()
        if any(w in q for w in ("complain", "complaint", "problem", "issue")):
            neg_topics = stats.get("negative_topics", {}) or {}
            top = list(neg_topics.items())[:3]
            detail = ", ".join(f"{k} ({v})" for k, v in top) or "no clearly dominant theme"
            return (
                f"{sentiment_sentence} The most common complaint themes are {detail}."
            )
        if any(w in q for w in ("like", "love", "enjoy", "positive", "praise")):
            pos_topics = stats.get("positive_topics", {}) or {}
            top = list(pos_topics.items())[:3]
            detail = ", ".join(f"{k} ({v})" for k, v in top) or "no clearly dominant theme"
            return (
                f"{sentiment_sentence} Positive reviews most often highlight {detail}."
            )

        topic_counts = stats.get("topic_breakdown", {}) or {}
        top_topics = sorted(topic_counts.items(), key=lambda kv: -kv[1])[:3]
        spam = stats.get("spam_count", 0)
        detail = ", ".join(f"{topic_label(t)} ({c})" for t, c in top_topics)
        return (
            f"{sentiment_sentence} The most discussed topics are {detail}, "
            f"and {spam} reviews are flagged as spam."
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
