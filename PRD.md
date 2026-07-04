# GovBid.AI — Product Requirements Document

**Version:** 1.0  
**Date:** June 2026  
**Author:** Deepesh Kumar Appar Senthilkumar  
**Competition:** Kaggle AI Agents Intensive Vibe Coding Capstone (deadline: July 7, 2026)  
**Track:** Agents for Business

---

## 1. Problem Statement

The US federal government awards **$700 billion per year** in contracts through a public
procurement process on SAM.gov. The system is designed to be fair. It is not, in practice,
fair.

**The information asymmetry:**
- Large prime contractors employ full-time Business Development (BD) teams that monitor
  SAM.gov daily, maintain agency relationships, and assemble proposal teams in advance.
- Small and mid-size contractors (10–50 employees) check SAM.gov when they have time.
  The same person doing client work also writes proposals. Win rates: 10–15%.

**The data:**
- 50,000+ active solicitations on SAM.gov at any time
- Average proposal writing cost: $5K–$50K per bid in staff time
- Average win rate for small firms: 10–15% (vs. 35–50% for firms with BD teams)
- Y Combinator 2026 explicitly named government contracting tooling as an underserved gap

**The opportunity:** The data is all public. The SAM.gov API is free. USASpending.gov
historical award data requires no API key. The only barrier is tooling.

---

## 2. Solution Overview

GovBid.AI is a multi-agent AI system that does in 90 seconds what a BD team does in a week:

1. **Find** — Scan SAM.gov for opportunities matching the contractor's capabilities
2. **Evaluate** — Parse RFP requirements, score fit, surface red flags
3. **Prioritize** — Estimate win probability using historical award data
4. **Draft** — Generate compliant federal proposal sections

All through a conversational Streamlit interface backed by Google ADK agents and Gemini 2.0 Flash.

---

## 3. User Personas

### Primary: BD Lead at a Mid-Size IT Contractor
- 10–50 employees, $5M–$50M revenue
- Primary NAICS codes: 541511, 541512, 541519 (IT services)
- May have SBA small business certifications (8(a), HUBZone, WOSB, SDVOSB)
- Spends 10–20 hours/week on BD activities
- Currently uses: SAM.gov website, Excel tracker, Word proposal templates

### Secondary: Owner/Operator of a Small GovCon Firm
- Under 10 employees
- BD = the owner's personal time
- Has won 1–3 government contracts before
- Needs: to know WHICH contracts to bid on, not just which ones exist

---

## 4. Core Features

### 4.1 Opportunity Discovery (Bid Scanner Agent)
**What it does:** Searches SAM.gov for active solicitations matching the user's profile.

**Inputs:**
- Keywords (e.g., "AI machine learning", "cloud migration", "cybersecurity")
- NAICS code(s)
- Set-aside eligibility (Small Business, 8(a), HUBZone, WOSB, SDVOSB)
- Posted within N days

**Outputs:**
- Ranked list of opportunities (title, agency, deadline, estimated value, set-aside, relevance score)
- Deadline urgency flags (🔴 = within 14 days)
- Auto-saved to local SQLite database
- Upcoming deadline alerts

**Data source:** SAM.gov Opportunities API v2 (free key); mock data fallback

---

### 4.2 Requirements Analysis (Requirements Analyzer Agent)
**What it does:** Parses an RFP text and produces a structured analysis.

**Inputs:**
- RFP text (paste from solicitation)
- Company profile (capabilities, certifications)

**Outputs:**
- GO / NO-GO / CONDITIONAL GO recommendation
- Fit score (0–100)
- Compliance checklist (SAM registration, NAICS match, clearance, past performance)
- Technical requirements extracted (keywords: cloud, FedRAMP, agile, etc.)
- Red flags (incumbent mentioned, TS/SCI required, sole source justification, etc.)
- Evaluation criteria and weights (LPTA vs. Best Value)

**Data source:** Local regex/keyword analysis (no external API)

---

### 4.3 Win Probability Assessment (Win Probability Agent)
**What it does:** Estimates the probability of winning a specific opportunity.

**Inputs:**
- Company fit score (from Requirements Analyzer)
- Past performance count
- Incumbent status
- Years of relationship with agency
- Contract size
- Set-aside type

**Outputs:**
- Win probability % with label (High/Moderate/Low/Very Low)
- Expected value (probability × contract value) — the real decision metric
- Score breakdown by factor
- Historical competition analysis from USASpending.gov (who won in this NAICS)
- Strategic recommendations

**Data source:** USASpending.gov (live, no key required); local DB

---

### 4.4 Proposal Drafting (Proposal Drafter Agent)
**What it does:** Generates compliant federal proposal sections.

**Sections produced:**
- Executive Summary (1–2 pages)
- Technical Approach (highest-weighted factor)
- Past Performance (CPARS-style reference entries)
- Management Approach (PM bio, team structure, risk management)

**Design principle:** All drafts include explicit `[bracketed placeholders]` for company-specific
content. The agent never fabricates experience or credentials.

**Persistence:** All drafts saved to local SQLite and retrievable by opportunity ID.

---

### 4.5 Opportunity Pipeline (Streamlit Tab)
**What it does:** Shows all tracked opportunities in a table with status, deadline, win score.

**Statuses:** tracking → bid_yes → in_progress → submitted → won / lost / no_bid

---

## 5. Technical Requirements

### 5.1 Agent Architecture
- Root orchestrator agent using Google ADK `Agent` class
- 4 specialist sub-agents registered as `sub_agents`
- All tools implemented as `FunctionTool`-wrapped typed Python functions
- Gemini 2.0 Flash as the LLM for all agents

### 5.2 MCP Server
- `mcp_servers/sam_gov_mcp.py` using `mcp.server.Server` with stdio transport
- Exposes 4 tools: `search_opportunities`, `get_opportunity_detail`, `get_award_history`, `check_deadlines_today`
- Falls back to mock data when no `SAM_GOV_API_KEY`

### 5.3 Data Storage
- Local SQLite database (`data/govbid.db`)
- Tables: `opportunities`, `proposals`, `searches`
- No PII in DB (no personal names or EINs from users)

### 5.4 Security Requirements
- No API keys in source code (env vars only)
- `.gitignore` excludes `.env` and `data/`
- No company data transmitted to external services
- Search queries contain only keywords, never company names/EINs

### 5.5 Graceful Degradation
| Condition | Behavior |
|-----------|----------|
| No `SAM_GOV_API_KEY` | Mock data (4 realistic opportunities) |
| No `GOOGLE_API_KEY` | Template-based fallback responses |
| USASpending timeout | Returns `[]`, no crash |
| SQLite path issue | Auto-creates `data/` directory |

### 5.6 Deployability
- `streamlit run app.py` for local
- Docker via `Dockerfile` in README
- Python 3.11+

---

## 6. Competition Criteria Mapping

| Kaggle Criterion | Implementation | Weight |
|-----------------|----------------|--------|
| Multi-agent ADK system | Root orchestrator + 4 sub-agents | Core |
| MCP Server | `sam_gov_mcp.py` with 4 tools over stdio | Core |
| Security features | Local data, env-var isolation, no cred storage | Core |
| Deployable | Streamlit + Docker | Core |
| Agent skills | `FunctionTool` in all 4 agents | Core |
| Antigravity | `ANTIGRAVITY.ipynb` notebook | Bonus |

---

## 7. Success Metrics

| Metric | Target |
|--------|--------|
| Time to find 10 relevant opportunities | < 60 seconds |
| Time to GO/NO-GO recommendation | < 2 minutes |
| Time to win probability estimate | < 30 seconds |
| Time to first proposal section draft | < 5 minutes |
| System works without any API keys | ✅ (mock mode) |
| All files pass syntax check | ✅ |
| Core tools run end-to-end | ✅ |

---

## 8. Out of Scope

- Submitting proposals directly to SAM.gov (agent drafts only, human submits)
- Email/outreach to contracting officers (no authenticated external service access)
- PDF generation of proposal documents (text output only in this version)
- CAGE code registration assistance
- Subcontractor search and matching

---

## 9. Future Enhancements (Post-Competition)

- PDF export of full proposal packages
- Email alerts for new matching opportunities (scheduled task)
- IDIQ/GWAC vehicle tracking (GSA Schedules, SEWP, CIO-SP4)
- Teaming partner matching (find complementary firms for large bids)
- Real-time Q&A amendment monitoring (SAM.gov publishes amendment notices)
- Integration with FPDS for past performance auto-population

---

## 10. File Reference

| File | Purpose |
|------|---------|
| `app.py` | Streamlit UI entry point |
| `agents/orchestrator.py` | Root ADK agent, routing logic |
| `agents/bid_scanner_agent.py` | SAM.gov search + deadline tracking |
| `agents/requirements_analyzer_agent.py` | RFP parsing + fit scoring |
| `agents/win_probability_agent.py` | Win % + competitive intel |
| `agents/proposal_drafter_agent.py` | Proposal section generation |
| `mcp_servers/sam_gov_mcp.py` | MCP server (stdio) |
| `tools/sam_api.py` | SAM.gov + USASpending API clients |
| `tools/database.py` | SQLite CRUD |
| `CLAUDE.md` | Claude Code context file |
| `PRD.md` | This document |
| `README.md` | Setup + architecture |
| `KAGGLE_WRITEUP.md` | Competition writeup |
| `ANTIGRAVITY.ipynb` | Notebook for Kaggle Antigravity feature |
