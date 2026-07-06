# 🏛️ GovBid.AI — Federal Contract Intelligence

> A multi-agent AI system that scans SAM.gov for live contract opportunities, analyzes RFP requirements, estimates win probability, and drafts federal proposals — all from a single Streamlit interface.

**Track:** Agents for Business  
**Course:** Kaggle AI Agents: Intensive Vibe Coding with Google  
**Built with:** Google ADK · Gemini 2.0 Flash · MCP Server · SAM.gov API · USASpending.gov · Streamlit · SQLite

---

## The Problem

The US federal government spends **$700 billion per year** on contracts. Mid-size contractors (10–50 employees) win only **10–15% of bids** and spend **$50,000–$100,000 per year** on proposal writing labor — mostly on bids they're going to lose.

The problem is information asymmetry. Large primes have dedicated BD teams monitoring SAM.gov daily, teams of writers for proposal sections, and years of historical intel on which agencies award to whom. Small businesses have someone refreshing SAM.gov in a Chrome tab between client calls.

GovBid.AI closes that gap with a four-agent system that does in 90 seconds what a BD team does in a week.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                     Streamlit Web Interface                           │
│            (Chat · Opportunity Pipeline · Architecture)               │
└──────────────────────────┬───────────────────────────────────────────┘
                           │ user message + company profile context
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    GovBid Orchestrator                                │
│                Root Agent — Gemini 2.0 Flash                         │
│         Routes to specialist sub-agents based on intent              │
└──────┬───────────────┬──────────────────┬──────────────┬────────────┘
       │               │                  │              │
       ▼               ▼                  ▼              ▼
┌────────────┐  ┌────────────────┐  ┌──────────────┐  ┌─────────────┐
│ Bid        │  │ Requirements   │  │ Win          │  │ Proposal    │
│ Scanner    │  │ Analyzer       │  │ Probability  │  │ Drafter     │
│ Agent      │  │ Agent          │  │ Agent        │  │ Agent       │
└─────┬──────┘  └───────┬────────┘  └──────┬───────┘  └──────┬──────┘
      │                 │                  │                  │
      ▼                 │                  ▼                  ▼
┌──────────────┐        │         ┌────────────────┐  ┌─────────────┐
│ SAM.gov MCP  │        │         │ USASpending    │  │ Local       │
│ Server       │        │         │ .gov API       │  │ SQLite DB   │
│ (stdio)      │        │         │ (no key req'd) │  │             │
└──────────────┘        │         └────────────────┘  └─────────────┘
                        ▼
              ┌──────────────────┐
              │ RFP text parsing │
              │ + fit scoring    │
              └──────────────────┘
```

### Agent Responsibilities

| Agent | Responsibility | Key Tools |
|-------|---------------|-----------|
| **Orchestrator** | Routes intent to specialist agents | Sub-agent delegation |
| **Bid Scanner Agent** | Searches SAM.gov, scores relevance, tracks deadlines | `scan_for_opportunities`, `check_upcoming_deadlines`, `research_award_history` |
| **Requirements Analyzer Agent** | Parses RFP text, scores company fit, GO/NO-GO | `extract_requirements`, `score_company_fit`, `identify_evaluation_criteria` |
| **Win Probability Agent** | Estimates win %, compares opportunities, competitive intel | `estimate_win_probability`, `compare_opportunities`, `analyze_competition` |
| **Proposal Drafter Agent** | Drafts Executive Summary, Technical Approach, Past Performance | `draft_executive_summary`, `draft_technical_approach`, `draft_past_performance` |

### MCP Server

| Server | Purpose | Transport |
|--------|---------|-----------|
| `mcp_servers/sam_gov_mcp.py` | Wraps SAM.gov Opportunities API v2 + deadline monitoring; falls back to mock data | stdio |

---

## Competition Requirements

| Requirement | Where Implemented |
|-------------|-------------------|
| ✅ Multi-agent ADK system | `agents/orchestrator.py` + 4 sub-agents |
| ✅ MCP Server | `mcp_servers/sam_gov_mcp.py` |
| ✅ Security features | Local-only storage, no credential storage, env-var isolation |
| ✅ Deployable | Streamlit + Docker |
| ✅ Agent skills / FunctionTools | All 4 sub-agents use typed `FunctionTool` wrappers |

---

## Project Structure

```
govbid/
├── app.py                           # Streamlit web app (main entry point)
├── requirements.txt
├── .env.example                     # Environment variable template
├── .gitignore
│
├── agents/
│   ├── orchestrator.py              # Root agent — routes to sub-agents
│   ├── bid_scanner_agent.py         # SAM.gov search + deadline tracking
│   ├── requirements_analyzer_agent.py  # RFP parsing + fit scoring
│   ├── win_probability_agent.py     # Win % estimation + competitive intel
│   └── proposal_drafter_agent.py   # Proposal section generation
│
├── mcp_servers/
│   └── sam_gov_mcp.py              # MCP server wrapping SAM.gov API
│
└── tools/
    ├── sam_api.py                  # SAM.gov + USASpending.gov API clients
    └── database.py                 # SQLite CRUD for opportunities + proposals
```

---

## Setup

### Prerequisites

- Python 3.11+
- Google AI Studio API key — [get free key](https://aistudio.google.com/app/apikey)
- SAM.gov API key — [get free key](https://api.sam.gov) (entity registration required)

The system runs without a SAM.gov key using realistic mock data.

### Installation

```bash
git clone https://github.com/DeepeshkumarApparSenthilkumar/GovBidAI.git
cd govbid-ai
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env — add GOOGLE_API_KEY and optionally SAM_GOV_API_KEY
streamlit run app.py
```

Opens at `http://localhost:8501`.

### Test MCP Server Standalone

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python mcp_servers/sam_gov_mcp.py
```

---

## Deployment (Docker)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t govbid-ai .
docker run -p 8501:8501 --env-file .env govbid-ai
```

---

## Security Design

- **No credential storage** — SAM.gov API key in `.env` only, never in code or database
- **Local-first data** — All opportunity and proposal data lives in local SQLite
- **No PII transmitted** — Search queries contain only keywords; no company names, EINs, or personal data sent to external APIs
- **Environment isolation** — `.gitignore` excludes `.env` and `data/` directory

---

## Live Data Sources

| Source | Data | Key Required |
|--------|------|-------------|
| [SAM.gov Opportunities API v2](https://open.gsa.gov/api/get-opportunities-public-api/) | Active RFPs, RFQs, Sources Sought | Free (register at api.sam.gov) |
| [USASpending.gov API](https://api.usaspending.gov/) | Historical contract awards + winner data | None |

---

## Demo Script (5-Minute Video)

1. **[0:00–0:30]** Problem: "Small contractors are blind to 95% of government opportunities. GovBid.AI is the BD team they can't afford to hire."
2. **[0:30–1:15]** Architecture: show the 4-agent diagram and MCP server
3. **[1:15–2:15]** Live demo: "Find AI contracts for a small business" → show live SAM.gov results with relevance scores and deadline flags
4. **[2:15–3:15]** Analysis: "Analyze the Army AI/ML RFP" → show GO/NO-GO decision, fit score, compliance checklist
5. **[3:15–4:00]** Win probability: "What's our chance of winning?" → show probability, score breakdown, USASpending competitive intel
6. **[4:00–5:00]** Proposal draft: "Draft the technical approach" → show generated proposal section; Pipeline tab showing all tracked opportunities

---

## Author

Deepesh Kumar Appar Senthilkumar  
M.S. Artificial Intelligence, Illinois Institute of Technology  
dapparsenthilkumar@hawk.illinoistech.edu
