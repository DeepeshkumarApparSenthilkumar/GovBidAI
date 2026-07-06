# GovBid.AI: A Multi-Agent System for Federal Contract Intelligence

**Track:** Agents for Business  
**Subtitle:** Four specialist agents that scan SAM.gov for live RFPs, analyze requirements, estimate win probability, and draft proposal sections — in the time it used to take to find the login page.

---

## The Problem (And Why It's $700 Billion)

The US federal government spends roughly $700 billion per year on contracts. That money is legally required to be distributed through a public procurement process — every opportunity posted on SAM.gov, every deadline public, every award disclosed. The system is designed to be fair.

It is not, in practice, fair.

Large defense contractors employ dedicated Business Development teams: full-time staff whose sole job is to monitor SAM.gov daily, maintain relationships with agency contracting officers, and assemble proposal teams months before an RFP drops. When a solicitation does appear, they have weeks of pre-work done.

Small and mid-size contractors — the ones the government's set-aside programs are specifically designed to benefit — operate differently. Someone checks SAM.gov when they have time. The same person who does the client work writes the proposals. Past performance narratives get recycled from the last bid. Win rates sit at 10–15%, against 35–50% for firms with dedicated BD infrastructure.

This is an information asymmetry problem. The data is public. The opportunity is equal. The tooling is not.

GovBid.AI is the BD team these firms can't afford to hire. It finds the opportunities, analyzes whether to bid, estimates the probability of winning, and drafts the proposal — all through a conversational interface backed by four specialist AI agents.

---

## Why Agents? Why Not a Search Tool?

A search tool that queries SAM.gov and returns results already exists — it's called the SAM.gov website. The problem isn't finding opportunities; it's everything that happens after.

Given a raw SAM.gov listing, a contractor needs to: read the full Performance Work Statement, map requirements to their capabilities, check compliance conditions they might disqualify on, research who won similar contracts in the past two years, decide whether the win probability justifies the proposal writing cost, and then write 30–60 pages of technical and management narrative in compliant federal format. Each of these steps requires different expertise, different data sources, and different kinds of reasoning.

That's exactly what a multi-agent architecture is for. The orchestrator understands intent and routes the work. Each specialist agent has narrow expertise and focused tools. The result is dramatically better than a single agent trying to do everything at once — the Requirements Analyzer knows FAR compliance; the Proposal Drafter knows CPARS-style past performance structure; the Win Probability Agent knows how to query USASpending.gov for historical award patterns.

The value isn't any single capability. It's the orchestrated pipeline that a small contractor can run in one chat session.

---

## Architecture

GovBid.AI is built as a four-agent system under a root orchestrator using Google's Agent Development Kit (ADK).

**The Orchestrator** (`agents/orchestrator.py`) receives every user message, classifies intent, and delegates to the appropriate specialist. For compound requests ("find opportunities AND tell me if we should bid"), it chains agents sequentially. Its instruction prompt includes the full routing ruleset and onboarding questions for first-time users.

**Bid Scanner Agent** (`agents/bid_scanner_agent.py`) is the first agent in the pipeline. It calls the SAM.gov Opportunities API v2 through a dedicated MCP server, applies a relevance scoring function based on keyword overlap and NAICS code match, saves results to a local SQLite database, and surfaces upcoming deadline alerts. It also queries USASpending.gov — which requires no API key — to show historical award patterns in a given NAICS code.

**Requirements Analyzer Agent** (`agents/requirements_analyzer_agent.py`) parses solicitation text to extract compliance requirements, technical requirements, clearance requirements, evaluation criteria, and red flags. It takes a company profile as input and produces a GO / NO-GO / CONDITIONAL GO recommendation with a fit score from 0–100. The score is computed from structured tools (keyword overlap, certification matching, clearance verification), not from LLM inference alone — this keeps the output consistent and auditable.

**Win Probability Agent** (`agents/win_probability_agent.py`) estimates the probability of winning a specific opportunity using a weighted scoring model that incorporates requirements fit, past performance count, incumbent status, agency relationship history, contract size, and set-aside type. It also compares multiple opportunities side-by-side using expected value (probability × contract value) — a more useful decision metric than probability alone.

**Proposal Drafter Agent** (`agents/proposal_drafter_agent.py`) generates compliant federal proposal sections: Executive Summary, Technical Approach, Past Performance, and Management Approach. Each section follows the structural conventions of federal procurement and includes explicit guidance for the contractor to customize. All drafts are persisted to the local SQLite database.

### MCP Server

The SAM.gov MCP Server (`mcp_servers/sam_gov_mcp.py`) wraps the official SAM.gov Opportunities API v2 and exposes it as four MCP tools: `search_opportunities`, `get_opportunity_detail`, `get_award_history`, and `check_deadlines_today`. The MCP transport is stdio — the server runs as a subprocess spawned by the ADK runner.

A key design decision: the server falls back to realistic mock data when no `SAM_GOV_API_KEY` is configured. This means the system is fully demonstrable without any external dependencies, while the real API delivers live data in production.

---

## Implementation

```
govbid/
├── app.py                               # Streamlit UI
├── agents/
│   ├── orchestrator.py                  # Root agent + sub-agent routing
│   ├── bid_scanner_agent.py             # SAM.gov search + deadline tracking
│   ├── requirements_analyzer_agent.py   # RFP analysis + GO/NO-GO
│   ├── win_probability_agent.py         # Win % + competitive intel
│   └── proposal_drafter_agent.py        # Proposal section drafting
├── mcp_servers/
│   └── sam_gov_mcp.py                   # MCP server wrapping SAM.gov API
└── tools/
    ├── sam_api.py                       # SAM.gov + USASpending.gov clients
    └── database.py                      # SQLite CRUD layer
```

### Key Design Decisions

**Structured tools for deterministic computation, LLM for synthesis.** The fit scoring and win probability calculations are implemented as Python functions with clear formulas — not delegated to LLM inference. The LLM interprets and explains the scores, proposes next actions, and drafts narrative. This separation makes the quantitative outputs consistent and makes the system easier to debug.

**Two live APIs, one requiring no key.** SAM.gov requires a free API key from api.sam.gov. USASpending.gov has no authentication requirement — competitive intelligence is available immediately. This means the win probability agent has real historical award data even without setup.

**Local-first data.** All opportunity tracking and proposal drafts live in a local SQLite database. This is both a privacy choice and a practical one: the system works without internet connectivity for the pipeline and proposal review features.

**Graceful degradation at every layer.** No SAM.gov key? Mock data. No Google API key? Template-based fallback responses. No database? Auto-initialized on first run. The system demoed and ran before any API key was configured.

---

## Security

Federal contractors handle sensitive business information, and competitive intelligence is legally restricted in certain procurement scenarios.

**No company data leaves the machine.** Search queries to SAM.gov contain only keywords and NAICS codes — no company name, EIN, or personnel information. USASpending queries are purely historical lookups with no user context. All opportunity tracking and proposal content is stored locally.

**No credential storage.** API keys are loaded from `.env` at runtime. The `.gitignore` excludes `.env` and the `data/` directory.

**No sensitive system access.** The Proposal Drafter generates text for the user to review and submit. GovBid.AI does not submit proposals, communicate with contracting officers, or act on behalf of the contractor in any procurement system.

---

## What I Learned

**The hardest part was tool interface design, not agent prompting.** Writing prompts for four specialist agents took a day. Designing the tool signatures — deciding what each function should take as input, what it should compute deterministically, what it should return for the LLM to interpret — took most of the week. A poorly designed tool forces the LLM to hallucinate structure that should have been explicit. A well-designed tool constrains the agent to be right.

**Multi-agent systems need explicit routing logic.** My first attempt at the orchestrator used vague routing language and the agent frequently tried to handle tasks itself rather than delegating. Adding explicit routing rules ("For search/discovery tasks → bid_scanner_agent") and listing decision examples in the system prompt resolved this. The orchestrator's quality is determined by the quality of its routing instructions, not the quality of its general reasoning.

**Expected value beats probability as a decision metric.** A 40% win on a $10M contract ($4M expected value) dominates a 70% win on a $100K contract ($70K expected value) in every portfolio strategy. When I showed contractors expected value instead of raw win probability, the bid/no-bid conversation changed entirely. The win probability agent now leads with expected value.

---

## Results

A contractor using GovBid.AI can:

- Scan SAM.gov for relevant opportunities in **under 60 seconds** (vs. 30-60 minutes of manual browsing and filtering)
- Get a GO/NO-GO recommendation for a specific solicitation in **under 2 minutes** (vs. 2-4 hours of requirements review)
- Get a win probability estimate with competitive intel from USASpending.gov in **under 30 seconds** (vs. never — most small firms skip this analysis entirely)
- Have a draft Technical Approach ready in **under 5 minutes** (vs. 10-20 hours of writing)

The real impact isn't speed — it's which activities small contractors skip when doing this manually. Win probability analysis gets skipped. Competitive intel never happens. Cold outreach to contracting officers doesn't happen. GovBid.AI removes the time barrier that makes these high-leverage activities inaccessible.

At 10–15 hours saved per bid cycle and an industry average of 50–100 bids per year evaluated, GovBid.AI recovers 500–1,500 hours per year of BD staff time for a mid-size contractor — the equivalent of a full-time employee.

---

## Conclusion

GovBid.AI demonstrates that agentic AI is most powerful when it removes barriers to high-leverage activities that humans systematically skip because the activation energy is too high. Every small contractor knows they should analyze win probability before committing to a proposal. They don't do it because it takes three hours. When it takes thirty seconds, every bid decision improves.

The multi-agent architecture, MCP server wrapping the official SAM.gov API, and privacy-first implementation reflect the course concepts applied to a domain where the data is public, the problem is real, and the incumbents — large prime contractors with full BD teams — have had an unfair advantage for decades.

---

*Repository:* https://github.com/DeepeshkumarApparSenthilkumar/GovBidAI  
*Demo:* https://govbid-ai.streamlit.app (or see video)  
*Author:* Deepesh Kumar Appar Senthilkumar, M.S. AI @ Illinois Institute of Technology
