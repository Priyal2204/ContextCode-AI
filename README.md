# ContextCode AI
### Repository-Aware Contextual Reasoning Assistant for Debugging, Code Review and Secure Development

> **100% free to run.** No paid APIs required. Works with a free Google AI Studio key, local Ollama models, or a built-in mock mode.

---

## Architecture

```mermaid
graph TD
    UI[React + Vite Frontend]
    API[FastAPI Backend]
    PARSER[AST Parser\npython ast module]
    GRAPH[Context Graph\nNetworkX]
    EMBED[Embeddings\nsentence-transformers\nall-MiniLM-L6-v2]
    CHROMA[ChromaDB\nLocal Vector Store]
    LLM[LLM Provider\nGemini / Ollama / Mock]
    DB[SQLite\nHistory + Feedback]
    VALID[Citation Validator]
    RISK[Risk Scorer]
    SEC[Security Scanner]
    GIT[GitPython\nCommit History]

    UI -->|HTTP/REST| API
    API --> PARSER
    API --> GRAPH
    API --> CHROMA
    API --> LLM
    API --> DB
    API --> VALID
    API --> RISK
    API --> SEC
    PARSER --> GRAPH
    PARSER --> EMBED
    EMBED --> CHROMA
    GIT --> GRAPH
    CHROMA -->|top-k chunks| LLM
    GRAPH -->|callers/callees| LLM
    LLM -->|response| VALID
    VALID -->|annotated| UI
```

---

## Features

| Feature | Description |
|---------|-------------|
| 🔍 Repository Indexing | AST parse all `.py` files, build context graph, embed chunks, index git history |
| 🐛 Debug Mode | Root cause from stack trace + causal chain + suggested fix as diff |
| 📋 PR Review | Regression detection, convention checks, security scan, risk level |
| 💬 Codebase Q&A | Chat-style questions answered with file:line citations |
| 🔒 Security Scanner | 13 rule-based checks: SQL injection, hardcoded secrets, eval, pickle, etc. |
| 🕸️ Impact Graph | Interactive view of what depends on any function |
| ✅ Evidence Validation | Every citation verified against actual repo, invalid ones flagged |
| 📊 Risk Scoring | Low/Medium/High from impact spread, test coverage, change size, security |
| 💾 History | Every analysis saved in SQLite with search and export |
| 👍 Feedback Loop | Thumbs up/down on every answer, accuracy stats on dashboard |
| 📤 Export | Any analysis as a Markdown report |

---

## Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### 1. Clone and install

```bash
git clone <this-repo>
cd contextcode-ai

# Backend dependencies
pip install -r requirements.txt

# Frontend dependencies
cd frontend && npm install && cd ..
```

### 2. Configure LLM provider

```bash
cp .env.example .env
# Edit .env to set your provider
```

**Option A — Google Gemini (free tier, recommended)**
1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Click **Get API Key** → Create a free key
3. Set in `.env`: `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=your_key_here`

**Option B — Ollama (100% local, no internet)**
1. Install from [ollama.ai](https://ollama.ai)
2. Run: `ollama pull qwen2.5-coder:1.5b`
3. Set in `.env`: `LLM_PROVIDER=ollama`

**Option C — Mock mode (zero setup, instant demo)**
```
LLM_PROVIDER=mock
```

### 3. Run

**Terminal 1 — Backend:**
```bash
# Windows
start_backend.bat

# Mac/Linux
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — Frontend:**
```bash
# Windows
start_frontend.bat

# Mac/Linux
cd frontend && npm run dev
```

Open **http://localhost:5173** in your browser.

### 4. Index the demo repo

```bash
python demo_index.py
```

This indexes the bundled `demo_repo/` (a Flask-style shop app with 3 seeded bugs and 20 commits of git history).

---

## Demo Bugs

The `demo_repo/` contains three seeded bugs you can demo instantly:

### Bug 1 — None/AttributeError
**File:** `app/orders.py:36`, `app/auth.py:23`  
**What:** `auth.get_user()` was refactored to return `None` instead of raising an exception, but callers weren't updated.  
**Demo:** Use the "Load Sample Error → Bug 1" button on the Debug page.

### Bug 2 — Wrong discount condition
**File:** `app/payments.py:34`  
**What:** `if discount > 1` should be `if 0 < discount <= 1` — no discount is ever applied.  
**Demo:** Load "Bug 2" sample on Debug page.

### Bug 3 — SQL injection + hardcoded secret
**Files:** `app/database.py:67`, `app/config.py:12`  
**What:** SQL built with f-string and `SECRET_KEY` hardcoded in source.  
**Demo:** Load "Bug 3" sample on PR Review or Security Scan page.

---

## Evaluation

Run the benchmark against all 3 seeded bugs:
```bash
python evaluate.py
```

Outputs a table comparing context-aware vs. no-context accuracy, citation validity, and response times. Results saved to `results.json` and shown in the **Evaluation** dashboard tab.

---

## Project Structure

```
contextcode-ai/
├── backend/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Environment config
│   ├── parser_module/       # AST code parser
│   ├── graph/               # NetworkX context graph
│   ├── indexer/             # Repository indexing pipeline
│   ├── retriever/           # ChromaDB semantic retrieval
│   ├── llm/                 # Gemini / Ollama / Mock provider
│   ├── reasoner/            # Prompt building + LLM calls
│   ├── validator/           # Citation validation
│   ├── risk/                # Risk scoring
│   ├── security/            # Security rule scanner
│   ├── api/                 # FastAPI routes + schemas
│   └── db/                  # SQLAlchemy models + session
├── frontend/
│   └── src/
│       ├── pages/           # 8 dashboard pages
│       ├── components/      # Layout, AnalysisResult, IndexStatus
│       └── utils/           # API client, helpers
├── demo_repo/               # Sample Flask shop app with bugs
│   └── app/                 # auth, orders, payments, users, ...
├── tests/                   # pytest unit tests (46 tests)
├── evaluate.py              # Benchmark script
├── demo_index.py            # One-click demo indexer
├── requirements.txt
└── .env.example
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | System health + provider status |
| POST | `/api/index` | Start indexing a repository |
| GET | `/api/index/status` | Indexing progress |
| POST | `/api/debug` | Root cause analysis |
| POST | `/api/review` | PR/diff review |
| POST | `/api/ask` | Codebase Q&A |
| POST | `/api/security-scan` | Security scan |
| GET | `/api/impact/{func}` | Impact graph for function |
| GET | `/api/graph` | Full context graph |
| POST | `/api/feedback` | Submit feedback |
| GET | `/api/history` | Analysis history |
| GET | `/api/history/{id}` | Single analysis |
| GET | `/api/export/{id}` | Export as Markdown |
| GET | `/api/stats` | Dashboard stats |

Interactive docs: **http://localhost:8000/docs**

---

## Screenshots

*(Run the app to see the UI)*

- **Repository page** — Connect local path or GitHub URL, watch live indexing progress
- **Debug page** — Paste error + stack trace, get root cause with file:line citations
- **PR Review page** — Paste diff with side-by-side preview, get findings by severity
- **Security page** — One-click repo scan or paste a diff for targeted checks
- **Impact page** — Table view of all functions that depend on a given function
- **History page** — Split-panel with searchable list and full analysis detail
- **Evaluation page** — Benchmark metrics after running `evaluate.py`
