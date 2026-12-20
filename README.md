# RevBoostAI — eBay Motors Listing Optimizer

AI-powered audit and optimization tool built exclusively for eBay Motors parts sellers. Rewrites titles, enriches specs, benchmarks competitors, and scores listings from 0–100.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18 + Vite + Tailwind CSS |
| Backend | FastAPI + Uvicorn |
| Auth | JWT (python-jose) |
| Database | SQLite via SQLAlchemy |
| Embeddings | `BAAI/bge-small-en-v1.5` (HuggingFace) |
| Vector Search | FAISS |
| LLMs | SambaNova, Gemini (Google), Groq |
| Web Scraping | SerpApi (eBay search) |
| Research | Tavily API |
| Chatbot RAG | LangChain + PDF/TXT knowledge base |

---

## Project Structure

```
prouct optimization/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, all API routes
│   │   ├── auth.py            # Signup / login / JWT
│   │   ├── pipeline.py        # Core optimization pipeline
│   │   ├── chatbot.py         # RAG chatbot
│   │   ├── knowledge_base.py  # Loads PDF + TXT, builds vector store
│   │   ├── models.py          # SQLAlchemy DB models
│   │   ├── database.py        # DB connection
│   │   └── config.py          # Env vars, file paths
│   ├── data/
│   │   ├── cat_df.parquet                  # eBay category metadata
│   │   ├── fitnext_recommended_only.parquet # Item specifics / aspects
│   │   └── ebay_category_index.zip         # FAISS vector index
│   └── venv/
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── components/
│   │       ├── AuthPage.jsx        # Login / signup UI
│   │       ├── UrlInput.jsx        # Listing URL input
│   │       ├── ScoreSummary.jsx    # Before/after score
│   │       ├── ReportView.jsx      # Full audit report
│   │       ├── CompetitorPanel.jsx # Competitor benchmarks
│   │       ├── ListingTable.jsx    # Results table
│   │       └── ChatBot.jsx         # In-app chatbot
│   └── package.json
├── ebay_knowledge_base (2).txt  # RAG knowledge source
├── Final_Cleaned_Guide.pdf      # RAG knowledge source
└── my.env                       # Your API keys (never commit this)
```

---

## Setup & Run

### 1. Clone & configure environment

Copy `my.env` to `backend/.env` and fill in your keys:

```env
SERPAPI_API_KEY=your_key
SAMBANOVA_API_KEY=your_key
GOOGLE_API_KEY=your_key
GROQ_API_KEY=your_key
TAVILY_API_KEY=your_key
JWT_SECRET=some-random-secret
HF_HOME=E:/.cache/huggingface   # optional: redirect HuggingFace cache
ADMIN_EMAIL=you@example.com
ADMIN_PASSWORD=yourpassword
```

### 2. Run the Backend

```bash
cd backend
.\venv\Scripts\activate          # Windows
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

First startup downloads the `BAAI/bge-small-en-v1.5` embedding model (~130 MB) and extracts the FAISS index. Subsequent starts are fast.

### 3. Run the Frontend

```bash
cd frontend
npm install      # first time only
npm run dev      # starts on http://localhost:5173
```

---

## How It Works

```
User pastes eBay listing URL
        │
        ▼
FastAPI /api/optimize
        │
        ├── SerpApi → scrapes top eBay competitor listings
        ├── Tavily  → research web context for the part
        ├── FAISS   → matches best eBay category (vector similarity)
        ├── Parquet → fetches required item specifics for that category
        │
        └── LLM Chain (SambaNova / Gemini):
            ├── Rewrites title with high-traffic keywords
            ├── Fills in item specifics (brand, condition, part no.)
            ├── Generates optimized description
            └── Returns score 0–100 with fix recommendations
        │
        ▼
Frontend displays Before / After diff + Score Report
```

### Auth Flow

```
POST /auth/signup  →  creates user, returns JWT
POST /auth/login   →  validates credentials, returns JWT
All /api/* routes  →  require Bearer <token> header
Free tier          →  3 optimizations per day per user
```

### Chatbot (RAG)

The in-app chatbot uses LangChain RAG over two knowledge sources:
- `ebay_knowledge_base.txt` — eBay Motors listing rules and tips
- `Final_Cleaned_Guide.pdf` — internal optimization guide

---

## API Endpoints

| Method | Route | Description |
|---|---|---|
| `POST` | `/auth/signup` | Register new user |
| `POST` | `/auth/login` | Login, receive JWT |
| `POST` | `/api/optimize` | Run full listing optimization |
| `GET` | `/api/usage` | Check daily usage count |
| `POST` | `/api/chat` | Chatbot message |
| `GET` | `/health` | Health check |

---

## Free Tier Limits

| Plan | Optimizations/day |
|---|---|
| Free | 3 |
| Admin | Unlimited |

---

## Environment Variables Reference

| Variable | Purpose |
|---|---|
| `SERPAPI_API_KEY` | eBay competitor scraping |
| `SAMBANOVA_API_KEY` | Primary LLM for title/description rewriting |
| `GOOGLE_API_KEY` | Gemini Vision + fallback LLM |
| `GROQ_API_KEY` | Fast inference fallback |
| `TAVILY_API_KEY` | Web research for part context |
| `JWT_SECRET` | Token signing (keep secret) |
| `HF_HOME` | HuggingFace model cache directory |
| `ADMIN_EMAIL` | Auto-created admin account email |
| `ADMIN_PASSWORD` | Auto-created admin account password |

---

## Notes

- The FAISS index and parquet files must be present in `backend/data/` before startup — the app will not start without them.
- HuggingFace model is downloaded on first run. Set `HF_HOME` to a drive with enough space (model is ~130 MB).
- The `embeddings.position_ids UNEXPECTED` warning on startup is harmless — it is a known weight mismatch in BGE models that does not affect performance.
