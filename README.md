# PlayPulse AI — App Review Intelligence & Promotional Reply Copilot

## 1. Project Overview

PlayPulse AI is a full-stack web application that turns raw Google Play Store reviews into structured intelligence. It fetches public reviews (read-only), classifies sentiment, topic, urgency, and spam likelihood, and surfaces the results in a live dashboard. A built-in reply copilot drafts context-aware support and promotional responses in the reviewer's language. A RAG chatbot lets you query your review corpus in plain English. A competitor view compares two apps side-by-side.

**Compliance rule:** This application never posts reviews, ratings, or reply text to Google Play Store. All public data access is read-only. Every piece of generated reply text is a human-editable draft that you must copy and paste manually in Play Console. The app provides Copy, Approve, and CSV/JSON export actions to make that workflow smooth, but no automation crosses the write boundary.

---

## 2. Tech Stack

- **Backend:** Python 3.10+, FastAPI, Pydantic v2, SQLite via SQLAlchemy (sync), `google-play-scraper` with a bundled sample JSON fallback
- **AI / LLM:** Google Gemini API (`google-generativeai`); deterministic heuristic fallback when no API key is set
- **RAG / Search:** TF-IDF vectorizer (`scikit-learn`) over stored reviews, returning cited review IDs and snippets
- **Frontend:** React 18 (Vite), Tailwind CSS, Chart.js — minimalist black-and-white engineering aesthetic
- **Tests:** pytest (backend smoke + heuristic unit tests)

---

## 3. Prerequisites

| Tool | Minimum version |
|------|----------------|
| Python | 3.10 |
| pip | bundled with Python |
| Node.js | 18 |
| npm | bundled with Node.js |

---

## 4. Setup (Windows / VS Code)

### a) Open the project

Clone or download this repository, then open the folder in VS Code:

```
File → Open Folder → PlayPulse AI — App Review Intelligence & Promotional Reply Copilot
```

### b) Configure the environment

Copy the root-level template to `backend/.env` and (optionally) fill in your Gemini key:

```powershell
Copy-Item .env.example backend\.env
```

Open `backend/.env` and set your key if you have one — the app works fully without it:

```
GEMINI_API_KEY=your_gemini_api_key_here
APP_ENV=development
```

### c) Backend setup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### d) Frontend setup

```powershell
cd frontend
npm install
```

---

## 5. Running

### Backend

Run from the `backend/` directory with the virtual environment active:

```powershell
cd backend
.\venv\Scripts\activate
uvicorn main:app --reload --port 8000
```

The API is now available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### Frontend

In a separate terminal:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 6. Demo Mode

The app works fully offline without a Google Play account or Gemini API key.

**UI:** Check the **"Use Demo Data"** checkbox on the Ingest screen and submit any package name.

**API:** POST to `/api/ingest/` with `use_demo: true`:

```json
{
  "package_name": "com.example.app",
  "use_demo": true
}
```

The backend loads a bundled sample review dataset (`backend/data/sample_reviews.json`) and all features — analysis, replies, RAG chatbot, alerts — work against it.

---

## 7. Running Tests

```powershell
cd backend
.\venv\Scripts\activate
python -m pytest tests/ -v
```

The test suite covers:

- API endpoint smoke tests (ingestion, analysis, replies, chatbot, competitor, alerts)
- Heuristic sentiment/topic/spam classification unit tests
- RAG abstention logic (returns "insufficient evidence" when no matching reviews exist)

---

## 8. API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health probe — returns `{"status": "ok"}` |
| `POST` | `/api/ingest/` | Fetch reviews for a package (or load demo data) and store them |
| `GET` | `/api/analysis/reviews/{package_name}` | Paginated review listing with sentiment/topic/spam filters |
| `GET` | `/api/analysis/stats/{package_name}` | Aggregate stats: sentiment breakdown, topic counts, alert status |
| `GET` | `/api/analysis/alerts/{package_name}` | Priority alert check — flags spikes in 1–2 star ratings or crash mentions |
| `POST` | `/api/replies/generate` | Generate a draft reply for a review (support or promotional style) |
| `POST` | `/api/replies/approve/{review_id}` | Mark a draft reply as approved (still requires manual posting) |
| `GET` | `/api/replies/export/{package_name}` | Export all approved replies as JSON for manual posting in Play Console |
| `POST` | `/api/competitor/compare` | Compare two apps side-by-side on sentiment, rating, and top topics |
| `POST` | `/api/release-notes/generate` | Generate Play Store "What's New" copy and a social media draft from top positive reviews |
| `POST` | `/api/chat/` | RAG chatbot — answer a question grounded in stored reviews with cited snippets |

Full interactive docs (Swagger UI) are available at `http://localhost:8000/docs` when the backend is running.

---

## 9. ⚠️ Compliance Notice

> **This application does NOT post reviews, ratings, or replies to Google Play Store.**
>
> All generated text is a **draft for human review**. You must manually copy and paste replies in Google Play Console. The Export feature provides a JSON download for your records; it does not submit anything to any external service.

This constraint is enforced throughout the codebase: no endpoint or service writes to Google Play Store. The backend is read-only with respect to external platforms.

---

## 10. Folder Structure

```
PlayPulse AI — App Review Intelligence & Promotional Reply Copilot/
├── backend/
│   ├── data/
│   │   └── sample_reviews.json        # Bundled demo dataset
│   ├── routers/
│   │   ├── analysis.py                # Review listing, stats, alerts
│   │   ├── chatbot.py                 # RAG chatbot endpoint
│   │   ├── competitor.py              # Side-by-side comparison
│   │   ├── ingestion.py               # Review ingestion
│   │   ├── release_notes.py           # Release notes & social drafts
│   │   └── replies.py                 # Reply copilot (draft only)
│   ├── services/
│   │   ├── ai_service.py              # Gemini + heuristic fallback
│   │   ├── analysis_service.py        # Sentiment/topic/spam classification
│   │   ├── rag_service.py             # TF-IDF index and query
│   │   └── scraper.py                 # google-play-scraper + sample fallback
│   ├── tests/
│   │   ├── test_api.py                # Endpoint smoke tests
│   │   └── test_heuristics.py         # Classification unit tests
│   ├── database.py                    # SQLAlchemy engine and session
│   ├── main.py                        # FastAPI app entry point
│   ├── models.py                      # SQLAlchemy ORM models
│   ├── requirements.txt
│   └── schemas.py                     # Pydantic v2 request/response models
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── AlertBadge.jsx
│       │   ├── ChatBot.jsx
│       │   ├── CompetitorView.jsx
│       │   ├── IngestForm.jsx
│       │   ├── Layout.jsx
│       │   ├── ReleaseNotes.jsx
│       │   ├── ReplyCopilot.jsx
│       │   └── ReviewDashboard.jsx
│       ├── api.js                     # Centralized axios API client
│       └── App.jsx                    # Root component with routing
├── .env.example                       # Environment variable template
├── .gitignore
└── README.md
```

> **Note:** `backend/playpulse.db` is created at runtime and is excluded from version control. `frontend/dist/` is build output and is also excluded.

---

## 11. Deploy (GitHub + Live Link)

The backend also serves the built dashboard (`frontend/dist`) from the same
origin, so one web service gives you one live URL.

1. **Push to GitHub**
   - Create an empty repository on GitHub (e.g. `playpulse-ai`).
   - From the project root:
     ```
     git remote add origin https://github.com/<username>/playpulse-ai.git
     git push -u origin master
     ```
   - Secrets stay local: `backend/.env` is git-ignored; only `.env.example` ships.

2. **Deploy the live link (Render, free tier)**
   - On <https://render.com>, choose **New → Web Service** and connect the repo.
   - Render reads `render.yaml` at the repo root automatically: runtime Python,
     root directory `backend/`, build `pip install -r requirements.txt`,
     start `uvicorn main:app --host 0.0.0.0 --port $PORT`.
   - Add environment variable `GEMINI_API_KEY` (optional — without it the app
     runs in deterministic heuristic mode). Set `CORS_ORIGINS` only if you host
     the dashboard separately.
   - Your live link: `https://playpulse-ai.onrender.com` (name-adjusted).

3. **Notes for the deployed instance**
   - `frontend/dist` is committed on purpose so the single service can serve the
     dashboard. After changing frontend code, rebuild (`npm run build` inside
     `frontend/`) and commit the updated `dist/` before pushing.
   - SQLite is ephemeral on free hosting: ingested reviews live until the
     service restarts. Use **Load Demo Dataset** or fetch any public package to
     repopulate; all features (analysis, replies, RAG chat, alerts) work against
     whatever is currently stored.
   - Live Google Play fetching runs server-side from the host; if the host's
     egress is blocked the app automatically falls back to the bundled demo
     dataset and labels the source as `demo`.
