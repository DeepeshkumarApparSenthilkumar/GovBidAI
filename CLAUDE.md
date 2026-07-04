# GovBid.AI — Claude Code Context

## What This Project Is

GovBid.AI is a multi-agent federal contract intelligence system built for the
**Kaggle "AI Agents: Intensive Vibe Coding Capstone Project"** competition (deadline: July 7, 2026).

It helps small and mid-size government contractors find, evaluate, and bid on federal contracts
by connecting to the official SAM.gov API and USASpending.gov.

**Author:** Deepesh Kumar Appar Senthilkumar, M.S. AI @ Illinois Institute of Technology

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Gemini 2.0 Flash via `google-adk` |
| Agent framework | Google ADK (Agent Development Kit) |
| MCP transport | stdio (`mcp` Python library) |
| UI | Streamlit |
| Database | SQLite (stdlib `sqlite3`) |
| External APIs | SAM.gov Opportunities API v2, USASpending.gov |
| Python | 3.11+ |

---

## Project Structure

```
govbid/
├── CLAUDE.md                        ← You are here
├── PRD.md                           ← Full product requirements
├── README.md                        ← Setup + architecture diagram
├── KAGGLE_WRITEUP.md               ← Competition writeup (~2,100 words)
├── app.py                           ← Streamlit entry point (run this)
├── requirements.txt
├── .env.example                     ← Copy to .env and fill in keys
├── .gitignore
│
├── agents/
│   ├── orchestrator.py              ← Root ADK agent (start here to understand routing)
│   ├── bid_scanner_agent.py         ← Searches SAM.gov, scores relevance, tracks deadlines
│   ├── requirements_analyzer_agent.py ← Parses RFP text, GO/NO-GO decision
│   ├── win_probability_agent.py     ← Win % estimation, competitive intel
│   └── proposal_drafter_agent.py   ← Generates proposal sections
│
├── mcp_servers/
│   └── sam_gov_mcp.py              ← MCP server (4 tools over stdio)
│
└── tools/
    ├── sam_api.py                  ← SAM.gov + USASpending.gov API clients
    └── database.py                 ← SQLite CRUD layer
```

---

## Environment Variables

```bash
# Required for Gemini LLM
GOOGLE_API_KEY=your_key_here

# Required for live SAM.gov data (free at api.sam.gov)
# Without this, the system uses realistic mock data — fully functional for demos
SAM_GOV_API_KEY=your_key_here

# Optional
GOVBID_DB_PATH=data/govbid.db   # Default: data/govbid.db (auto-created)
```

---

## How to Run

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your keys
streamlit run app.py
```

The app opens at http://localhost:8501.

**Works without any API keys** — mock SAM.gov data is built in and the fallback response
system handles the UI without ADK.

---

## Agent Architecture

```
User message
    │
    ▼
orchestrator (root_agent)
    ├── bid_scanner_agent        → scan_for_opportunities(), check_upcoming_deadlines()
    ├── requirements_analyzer_agent → extract_requirements(), score_company_fit()
    ├── win_probability_agent    → estimate_win_probability(), analyze_competition()
    └── proposal_drafter_agent  → draft_technical_approach(), draft_past_performance()
```

The orchestrator routes based on intent keywords. Compound requests chain agents sequentially.

---

## MCP Server

`mcp_servers/sam_gov_mcp.py` exposes 4 tools over stdio:
- `search_opportunities` — SAM.gov keyword + NAICS + set-aside search
- `get_opportunity_detail` — Full details for a specific notice ID
- `get_award_history` — USASpending.gov historical awards (no key required)
- `check_deadlines_today` — Upcoming deadline alerts from local DB

Test standalone:
```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python mcp_servers/sam_gov_mcp.py
```

---

## Data Flow

```
User query
    → orchestrator (Gemini 2.0 Flash)
    → bid_scanner_agent
        → tools/sam_api.py → SAM.gov API (or mock data)
        → tools/database.py → data/govbid.db (SQLite, local)
    → requirements_analyzer_agent
        → regex + keyword analysis on RFP text (no external call)
    → win_probability_agent
        → tools/sam_api.py → USASpending.gov (live, no key)
        → tools/database.py → update win_score in DB
    → proposal_drafter_agent
        → tools/database.py → save proposal sections
```

---

## Competition Requirements Checklist

| Requirement | Status | Location |
|-------------|--------|----------|
| Multi-agent ADK system | ✅ | `agents/orchestrator.py` + 4 sub-agents |
| MCP Server | ✅ | `mcp_servers/sam_gov_mcp.py` |
| Security features | ✅ | Local-only data, no cred storage, env-var isolation |
| Deployable | ✅ | `streamlit run app.py` / Docker in README |
| Agent skills (FunctionTool) | ✅ | All 4 sub-agents |
| Antigravity | ✅ | See `ANTIGRAVITY.ipynb` |

---

## Key Design Decisions

1. **Structured tools for math, LLM for synthesis** — Win probability is computed by
   a deterministic Python function, not LLM guessing. The LLM interprets and explains.

2. **Mock fallback at every layer** — No SAM_GOV_API_KEY → mock data. No GOOGLE_API_KEY
   → template responses. App runs at every level of setup.

3. **Local-first** — All opportunity tracking and proposal drafts in local SQLite.
   No company data sent to external services.

4. **Two public APIs** — SAM.gov requires a free key. USASpending.gov requires nothing.
   Competitive intel is always live.

---

## Common Issues

**ImportError on `google.adk`** — install `google-adk>=0.3.0`. If unavailable, the fallback
response system handles all user requests with template-based answers.

**SQLite disk I/O error** — set `GOVBID_DB_PATH` to a writable path, e.g.
`export GOVBID_DB_PATH=/tmp/govbid.db`.

**SAM.gov 401 Unauthorized** — API key not set or not yet activated (can take 24h after
registration at api.sam.gov).

**USASpending timeout** — USASpending.gov is sometimes slow. The client returns `[]` on
timeout rather than crashing.
