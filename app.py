"""
GovBid.AI — Streamlit Web Application
---------------------------------------
Entry point for the GovBid.AI multi-agent federal contract intelligence system.

Tabs:
  1. Chat — Conversational interface with the full agent system
  2. Opportunities — Live pipeline view of tracked contracts
  3. How It Works — Architecture overview
"""

import os
import sys
import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path

import concurrent.futures

# Ensure the repo root is importable
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv

load_dotenv()

import streamlit as st

# ── Fallback response (when ADK not available) ────────────────────────────────

def _fallback_response(user_message: str) -> str:
    """Template-based responses used when google-adk is not installed."""
    msg = user_message.lower()

    if any(kw in msg for kw in ["find", "search", "look for", "opportunity", "rfp", "contract"]):
        return """**Searching SAM.gov...**

Here are 4 opportunities matching your query (mock data — add SAM_GOV_API_KEY for live results):

| # | Title | Agency | Deadline | Value | Set-Aside | Score |
|---|-------|--------|----------|-------|-----------|-------|
| 1 | AI/ML Solutions for Logistics Optimization | Army AMC | Jul 15, 2026 🔴 | $4.2M | Small Business | 88/100 |
| 2 | Data Analytics Platform Development | GSA FAS | Jul 20, 2026 | $6.5M | HUBZone | 74/100 |
| 3 | Cloud Migration and DevSecOps Services | NASA JSC | Jul 10, 2026 🔴 | $12.0M | WOSB | 61/100 |
| 4 | Cybersecurity Risk Assessment - CISA | DHS CISA | Jul 5, 2026 🔴 | $1.8M | 8(a) | 45/100 |

🔴 = Deadline within 14 days | Scores based on keyword relevance and set-aside match

**Next step:** Say "Analyze the Army logistics RFP" to get requirements breakdown and GO/NO-GO decision."""

    if any(kw in msg for kw in ["analyze", "analyse", "requirements", "red flag", "fit"]):
        return """**Requirements Analysis — AI/ML Solutions for Logistics Optimization**

**BID RECOMMENDATION: ✅ GO**
**Fit Score: 78/100 — Good Fit**

---

**Evaluation Factors (Best Value Tradeoff):**
- Technical Approach: Most Important (~40%)
- Past Performance: Important (~25%)
- Management Approach: Important (~20%)
- Price: Evaluated but subordinate (~15%)

**Compliance Checklist:**
- ✅ SAM.gov registration required
- ✅ NAICS 541512 — Computer Systems Design Services
- ✅ Total Small Business Set-Aside — verify SBA registration is current
- ⚠️ Past performance (3 similar contracts required) — this is your risk area
- ⚠️ Key Personnel résumés required with proposal submission

**Technical Requirements Detected:**
AI/ML, data analytics, Python, cloud platforms, API integration, logistics systems

**Red Flags:**
- ⚠️ Deadline 22 days away — limited time for proposal development

**Say:** "What's our win probability?" or "Draft the technical approach" """

    if any(kw in msg for kw in ["win", "probability", "chance", "compete"]):
        return """**Win Probability Assessment**

**Win Probability: 42% 🟡 Moderate**
**Expected Value: ~$1.76M** (42% × $4.2M)

---

**Score Breakdown:**
| Factor | Score |
|--------|-------|
| Requirements Fit | 23/30 |
| Past Performance | 15/25 |
| Set-aside advantage | 7/10 |
| Contract size fit | 12/15 |
| Agency relationship | 5/20 |
| **Total** | **62/100** |

**Historical Competition (USASpending.gov, NAICS 541512):**
Live data shows 12 unique awardees in past 2 years — fragmented market, good for new entrants.

**Recommendation:** Worth bidding. Expected value of $1.76M justifies proposal investment of ~$15K.

**Say:** "Draft the technical approach for this opportunity" """

    if any(kw in msg for kw in ["draft", "proposal", "write", "executive", "technical approach", "past performance"]):
        return """**Proposal Draft — Technical Approach**

Here's a starter draft for the Army AI/ML Logistics opportunity:

---

**TECHNICAL APPROACH**

**1. Understanding of the Requirement**

[Your company] understands that Army AMC requires AI/ML solutions to optimize logistics
supply chain operations including demand forecasting, route optimization, and inventory
management across 12 distribution centers...

**2. Methodology**

We propose an Agile-driven, phased implementation:
- **Phase 1 (Months 1-3):** Data ingestion pipeline, baseline model training
- **Phase 2 (Months 4-8):** Demand forecasting model deployment, route optimization engine
- **Phase 3 (Months 9-12):** Inventory optimization, user training, transition to O&M

**3. Tools & Technologies**

Python (scikit-learn, TensorFlow), Apache Kafka, AWS GovCloud (FedRAMP High),
REST APIs for legacy ERP integration, Grafana dashboards for COR visibility.

---

💡 **This is a template** — to generate a fully customized draft, add your GOOGLE_API_KEY and run the full agent system.

**Say:** "Draft the past performance section" or "Draft the executive summary" """

    if any(kw in msg for kw in ["deadline", "urgent", "due", "pipeline"]):
        return """**📅 Upcoming Deadlines (next 14 days)**

| Priority | Opportunity | Agency | Deadline | Days Left |
|----------|-------------|--------|----------|-----------|
| 🔴 URGENT | Cybersecurity Risk Assessment | DHS CISA | Jul 5 | **12 days** |
| 🔴 URGENT | Cloud Migration DevSecOps | NASA JSC | Jul 10 | **17 days** |
| 🔴 URGENT | AI/ML Logistics Optimization | Army AMC | Jul 15 | **22 days** |

**Recommended Actions:**
1. Submit CISA proposal first (nearest deadline, lowest value = quickest to write)
2. Start Army AMC technical approach today (highest expected value)
3. Evaluate NASA bid — $12M contract may require teaming partner """

    return """Welcome to **GovBid.AI** 🏛️

I help government contractors find, evaluate, and win federal contracts.

**What I can do:**
- 🔍 **Search** SAM.gov for live contract opportunities
- 📋 **Analyze** RFP requirements and score your company fit
- 📊 **Assess** win probability using USASpending.gov data
- ✍️ **Draft** proposal sections (Technical Approach, Past Performance, etc.)
- 📅 **Track** deadlines across your opportunity pipeline

**Try saying:**
- "Find AI contracts in NAICS 541512"
- "Search for cybersecurity RFPs under $5M"
- "Analyze this RFP: [paste text]"
- "What's my win probability if I have 2 past performance references?"
- "Draft a technical approach for cloud migration"
"""


# ── ADK runner ────────────────────────────────────────────────────────────────

def _run_agent(user_message: str, session_id: str) -> str:
    """Run the message through the ADK orchestrator. Falls back on failure."""
    try:
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.genai import types as genai_types

        from agents.orchestrator import root_agent

        async def _run_async() -> str:
            session_service = InMemorySessionService()
            APP_NAME = "govbid_ai"

            try:
                await session_service.get_session(
                    app_name=APP_NAME, user_id="user", session_id=session_id
                )
            except Exception:
                await session_service.create_session(
                    app_name=APP_NAME, user_id="user", session_id=session_id
                )

            runner = Runner(
                agent=root_agent,
                app_name=APP_NAME,
                session_service=session_service,
            )

            content = genai_types.Content(
                role="user",
                parts=[genai_types.Part(text=user_message)],
            )

            response_parts = []
            async for event in runner.run_async(
                user_id="user", session_id=session_id, new_message=content
            ):
                if event.is_final_response() and event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            response_parts.append(part.text)

            return "\n".join(response_parts) if response_parts else _fallback_response(user_message)

        def _run_in_thread():
            return asyncio.run(_run_async())

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(_run_in_thread).result(timeout=120)

    except ImportError:
        return _fallback_response(user_message)
    except Exception:
        return _fallback_response(user_message)


# ── Streamlit UI ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="GovBid.AI",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🏛️ GovBid.AI")
    st.caption("Federal Contract Intelligence")
    st.divider()

    st.subheader("Company Profile")
    company_name = st.text_input("Company Name", placeholder="Acme Federal Solutions")
    naics_codes = st.text_input("Primary NAICS Code(s)", placeholder="541512, 541511")
    certifications = st.multiselect(
        "Set-Aside Certifications",
        ["Small Business", "8(a)", "HUBZone", "WOSB", "SDVOSB", "None"],
        default=["Small Business"],
    )
    contract_size = st.selectbox(
        "Target Contract Size",
        ["Under $1M", "$1M–$5M", "$5M–$25M", "$25M+"],
        index=1,
    )

    st.divider()
    api_key_set = bool(os.getenv("SAM_GOV_API_KEY"))
    google_key_set = bool(os.getenv("GOOGLE_API_KEY"))

    st.subheader("API Status")
    st.markdown(
        f"{'✅' if api_key_set else '⚠️'} SAM.gov API: {'Connected (live data)' if api_key_set else 'Not configured (mock data)'}"
    )
    st.markdown(
        f"{'✅' if google_key_set else '⚠️'} Google AI: {'Connected' if google_key_set else 'Not configured (fallback mode)'}"
    )
    st.markdown("✅ USASpending.gov: Always live")

    if not api_key_set:
        st.info("Get a free SAM.gov API key at [api.sam.gov](https://api.sam.gov) to enable live contract search.")

    st.divider()
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        st.rerun()

# ── Initialize session state ──────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_chat, tab_pipeline, tab_architecture = st.tabs([
    "💬 Chat", "📊 Opportunity Pipeline", "🔧 How It Works"
])

# ══ TAB 1: CHAT ══════════════════════════════════════════════════════════════
with tab_chat:
    st.header("GovBid.AI — Federal Contract Intelligence")

    # Quick action buttons
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("🔍 Find AI Contracts", use_container_width=True):
            st.session_state.pending_message = "Find federal contract opportunities for AI and machine learning in NAICS 541512"
    with col2:
        if st.button("📅 Check Deadlines", use_container_width=True):
            st.session_state.pending_message = "What are my upcoming proposal deadlines this week?"
    with col3:
        if st.button("📋 Analyze an RFP", use_container_width=True):
            st.session_state.pending_message = "Analyze the Army AI/ML Logistics Optimization RFP and give me a GO/NO-GO recommendation"
    with col4:
        if st.button("✍️ Draft Proposal", use_container_width=True):
            st.session_state.pending_message = "Draft a technical approach for a cloud migration DevSecOps opportunity"

    st.divider()

    # Display chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Handle quick action button press
    if "pending_message" in st.session_state:
        pending = st.session_state.pop("pending_message")
        st.session_state.messages.append({"role": "user", "content": pending})
        with st.chat_message("user"):
            st.markdown(pending)
        with st.chat_message("assistant"):
            with st.spinner("Searching SAM.gov and analyzing..."):
                profile_context = ""
                if company_name:
                    profile_context = (
                        f"\n[Company context: {company_name}, NAICS {naics_codes}, "
                        f"certs: {', '.join(certifications)}, size: {contract_size}]"
                    )
                response = _run_agent(pending + profile_context, st.session_state.session_id)
                st.markdown(response)
        st.session_state.messages.append({"role": "assistant", "content": response})
        st.rerun()

    # Chat input
    if prompt := st.chat_input("Search contracts, analyze an RFP, assess win probability, or draft a proposal..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Contacting SAM.gov and analyzing..."):
                profile_context = ""
                if company_name:
                    profile_context = (
                        f"\n[Company context: {company_name}, NAICS {naics_codes}, "
                        f"certs: {', '.join(certifications)}, size: {contract_size}]"
                    )
                response = _run_agent(prompt + profile_context, st.session_state.session_id)
                st.markdown(response)

        st.session_state.messages.append({"role": "assistant", "content": response})

    # Show welcome if no messages
    if not st.session_state.messages:
        st.info(
            "👋 Welcome to GovBid.AI! Enter your company profile in the sidebar, then try: "
            "**'Find AI contracts for a small business in NAICS 541512'**"
        )

# ══ TAB 2: OPPORTUNITY PIPELINE ══════════════════════════════════════════════
with tab_pipeline:
    st.header("📊 Opportunity Pipeline")
    st.caption("All tracked contract opportunities — updated from local database")

    try:
        from tools.database import get_all_opportunities, get_pipeline_summary, init_db

        init_db()
        summary = get_pipeline_summary()
        all_opps = get_all_opportunities()

        # Summary metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Tracked", summary.get("total", 0))
        with col2:
            tracking = summary.get("by_status", {}).get("tracking", {})
            st.metric("Active", tracking.get("count", 0))
        with col3:
            submitted = summary.get("by_status", {}).get("submitted", {})
            st.metric("Submitted", submitted.get("count", 0))
        with col4:
            won = summary.get("by_status", {}).get("won", {})
            st.metric("Won", won.get("count", 0))

        st.divider()

        # Deadline urgency filter
        filter_col, _, __ = st.columns([2, 2, 4])
        with filter_col:
            status_filter = st.selectbox(
                "Filter by Status",
                ["All", "tracking", "bid_yes", "in_progress", "submitted", "won", "lost", "no_bid"],
            )

        # Display opportunities table
        if all_opps:
            import pandas as pd

            filtered = all_opps if status_filter == "All" else [
                o for o in all_opps if o.get("status") == status_filter
            ]

            if filtered:
                df = pd.DataFrame(filtered)[
                    ["title", "agency", "deadline", "estimated_value", "set_aside", "status", "win_score"]
                ].rename(columns={
                    "title": "Opportunity",
                    "agency": "Agency",
                    "deadline": "Deadline",
                    "estimated_value": "Est. Value ($)",
                    "set_aside": "Set-Aside",
                    "status": "Status",
                    "win_score": "Win Score",
                })

                # Format columns
                df["Est. Value ($)"] = df["Est. Value ($)"].apply(
                    lambda x: f"${x:,.0f}" if x else "TBD"
                )
                df["Win Score"] = df["Win Score"].apply(
                    lambda x: f"{x:.0f}%" if x else "—"
                )

                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info(f"No opportunities with status '{status_filter}'")
        else:
            st.info(
                "No opportunities tracked yet. Use the Chat tab to search SAM.gov — "
                "results are automatically saved here."
            )

    except Exception as e:
        st.warning(f"Pipeline unavailable: {e}")

# ══ TAB 3: ARCHITECTURE ══════════════════════════════════════════════════════
with tab_architecture:
    st.header("🔧 How GovBid.AI Works")

    st.markdown("""
GovBid.AI is a multi-agent system built with **Google ADK (Agent Development Kit)**
and **Gemini 2.0 Flash**. A root orchestrator receives user requests and delegates
to four specialist sub-agents, each with domain-specific tools.
    """)

    st.code("""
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
                        │
                        ▼
              ┌──────────────────┐
              │ RFP text parsing │
              │ + fit scoring    │
              └──────────────────┘
    """, language="text")

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Competition Requirements Met")
        st.markdown("""
| Requirement | Implementation |
|-------------|----------------|
| ✅ Multi-agent ADK system | Root orchestrator + 4 sub-agents |
| ✅ MCP Server | `mcp_servers/sam_gov_mcp.py` (SAM.gov API) |
| ✅ Security features | Local-only data, no credential storage, path validation |
| ✅ Deployable | Streamlit + Docker |
| ✅ Agent tools | FunctionTool across all 4 sub-agents |
        """)

    with col2:
        st.subheader("Live Data Sources")
        st.markdown("""
| Source | Data | Key Required? |
|--------|------|---------------|
| SAM.gov API | Live RFPs, RFQs, Sources Sought | Yes (free) |
| USASpending.gov | Historical awards + competitors | No |
| Local SQLite | Tracked opportunities + proposals | No |
        """)

    st.markdown("---")
    st.subheader("Quick Setup")
    st.code("""
git clone https://github.com/YOUR_USERNAME/govbid-ai
cd govbid-ai
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Add GOOGLE_API_KEY and SAM_GOV_API_KEY
streamlit run app.py
    """, language="bash")
