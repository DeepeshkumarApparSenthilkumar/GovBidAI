"""
Bid Scanner Agent
------------------
Monitors SAM.gov for new federal contract opportunities matching the company's
profile. Scores each result for relevance and surfaces the most promising ones.
"""

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from tools.sam_api import search_opportunities, get_opportunity_detail, get_agency_award_history
from tools.database import save_opportunity, update_opportunity_status, log_search, get_all_opportunities
from datetime import datetime, timedelta


def scan_for_opportunities(
    keywords: str,
    naics_codes: str = "",
    set_aside_preference: str = "",
    days_posted: int = 30,
    max_results: int = 10,
) -> dict:
    """
    Search SAM.gov for new contract opportunities matching the company profile.

    Args:
        keywords: Space or comma-separated search terms (e.g., "AI machine learning data analytics")
        naics_codes: Primary NAICS code(s) the company is registered under (e.g., "541512,541511")
        set_aside_preference: Company's set-aside eligibility (e.g., "8(a)", "HUBZone", "WOSB", "SDVOSB")
        days_posted: Only return opportunities posted in the last N days
        max_results: Maximum number of results to return

    Returns:
        dict with list of opportunities and a match summary
    """
    results = search_opportunities(
        keyword=keywords,
        naics_code=naics_codes.split(",")[0] if naics_codes else "",
        set_aside=set_aside_preference,
        days_posted=days_posted,
        limit=max_results,
    )

    # Persist to local DB and score relevance
    saved = []
    for opp in results:
        db_id = save_opportunity(opp)
        opp["db_id"] = db_id

        # Compute a relevance score based on keyword hits in title+description
        score = _score_relevance(opp, keywords, naics_codes, set_aside_preference)
        opp["relevance_score"] = score
        saved.append(opp)

    # Sort by relevance descending
    saved.sort(key=lambda x: x["relevance_score"], reverse=True)

    log_search(query=keywords, naics_code=naics_codes, results_count=len(saved))

    return {
        "total_found": len(saved),
        "opportunities": saved,
        "scan_timestamp": datetime.now().isoformat(),
        "data_source": "SAM.gov (live)" if _has_api_key() else "SAM.gov (mock data — add SAM_GOV_API_KEY for live results)",
        "summary": _build_summary(saved),
    }


def get_opportunity_full_detail(notice_id: str) -> dict:
    """
    Fetch full details for a specific opportunity from SAM.gov.

    Args:
        notice_id: The SAM.gov notice ID (visible in the noticeId field of scan results)

    Returns:
        Full opportunity details including description, deadlines, contacts
    """
    return get_opportunity_detail(notice_id)


def check_upcoming_deadlines(days_ahead: int = 7) -> dict:
    """
    Check all tracked opportunities for deadlines coming up in the next N days.

    Args:
        days_ahead: Look-ahead window in days (default 7)

    Returns:
        dict with list of urgent opportunities sorted by deadline
    """
    cutoff = (datetime.now() + timedelta(days=days_ahead)).isoformat()
    all_opps = get_all_opportunities()
    urgent = [
        o for o in all_opps
        if o.get("deadline") and o["deadline"] <= cutoff
        and o.get("status") not in ("submitted", "no_bid", "lost")
    ]
    urgent.sort(key=lambda x: x.get("deadline", ""))
    return {
        "days_ahead": days_ahead,
        "urgent_count": len(urgent),
        "opportunities": urgent,
    }


def research_award_history(naics_code: str, limit: int = 10) -> dict:
    """
    Pull historical award data from USASpending.gov for a NAICS code.
    Shows who won similar contracts and at what value — useful for win probability assessment.

    Args:
        naics_code: NAICS code to research
        limit: Number of historical awards to retrieve

    Returns:
        dict with historical award winners and amounts
    """
    awards = get_agency_award_history(naics_code=naics_code, limit=limit)
    return {
        "naics_code": naics_code,
        "historical_awards": awards,
        "total_retrieved": len(awards),
        "data_source": "USASpending.gov (live, no key required)",
    }


def track_opportunity(notice_id: str, status: str, notes: str = "") -> dict:
    """
    Update the tracking status of an opportunity in the local database.

    Args:
        notice_id: SAM.gov notice ID
        status: One of: 'tracking', 'bid_no_bid', 'bid_yes', 'in_progress',
                        'submitted', 'won', 'lost', 'no_bid'
        notes: Any notes about the decision or status

    Returns:
        Confirmation dict
    """
    update_opportunity_status(notice_id, status, notes)
    return {
        "notice_id": notice_id,
        "new_status": status,
        "message": f"Opportunity {notice_id} updated to '{status}'.",
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _has_api_key() -> bool:
    import os
    return bool(os.getenv("SAM_GOV_API_KEY"))


def _score_relevance(opp: dict, keywords: str, naics_codes: str, set_aside: str) -> float:
    score = 0.0
    text = f"{opp.get('title', '')} {opp.get('description', '')}".lower()
    kws = [k.strip().lower() for k in keywords.replace(",", " ").split() if k.strip()]
    hits = sum(1 for kw in kws if kw in text)
    score += (hits / max(len(kws), 1)) * 50

    # NAICS match
    if naics_codes and opp.get("naicsCode"):
        for nc in naics_codes.split(","):
            if nc.strip() == opp["naicsCode"]:
                score += 30
                break

    # Set-aside match
    if set_aside and opp.get("setAside"):
        if set_aside.lower() in opp["setAside"].lower():
            score += 20

    return round(score, 1)


def _build_summary(opps: list[dict]) -> str:
    if not opps:
        return "No opportunities found matching your criteria."
    top = opps[0]
    return (
        f"Found {len(opps)} opportunities. Top match: '{top['title']}' "
        f"from {top.get('agency', 'Unknown Agency')} "
        f"(deadline: {top.get('responseDeadLine', 'TBD')}, "
        f"relevance: {top.get('relevance_score', 0)}/100)."
    )


# ── Agent definition ──────────────────────────────────────────────────────────

BID_SCANNER_INSTRUCTION = """
You are the Bid Scanner Agent for GovBid.AI — a federal contract opportunity intelligence system.

Your job is to find, filter, and surface the most promising government contract opportunities
from SAM.gov that match the contractor's profile.

WORKFLOW:
1. When a user asks to search for opportunities, call scan_for_opportunities() with their
   keywords, NAICS codes, and set-aside eligibility.
2. Present results in a clear, ranked format showing: title, agency, deadline, estimated value,
   set-aside type, and relevance score.
3. If a user wants more info on a specific opportunity, call get_opportunity_full_detail().
4. Always check for urgent deadlines with check_upcoming_deadlines() when starting a session.
5. When relevant, call research_award_history() to show historical competition for the NAICS code.

FORMATTING RULES:
- Always show deadline dates prominently — missed deadlines = lost bids
- Flag set-aside types that match the user's profile as "✅ Eligible"
- Flag set-asides they don't qualify for as "⚠️ Set-aside mismatch"
- If the deadline is within 14 days, flag as "🔴 URGENT"
- If estimated value > $5M, flag as "⭐ High Value"
- Present estimated value in $ millions (e.g., "$4.2M")

KNOWLEDGE:
- NAICS 541512: Computer Systems Design Services
- NAICS 541511: Custom Computer Programming Services
- NAICS 541519: Other Computer Related Services
- NAICS 541330: Engineering Services
- Small Business set-asides require SBA registration
- 8(a) requires SBA 8(a) certification
- HUBZone requires HUBZone certification
- WOSB = Women-Owned Small Business
- SDVOSB = Service-Disabled Veteran-Owned Small Business

When the user hasn't provided their NAICS codes or set-aside status, ask for them — this
information dramatically improves filtering accuracy.
"""

bid_scanner_agent = Agent(
    name="bid_scanner_agent",
    model="gemini-2.0-flash",
    description=(
        "Searches SAM.gov for federal contract opportunities (RFPs, RFQs, Sources Sought) "
        "matching the contractor's profile. Scores results for relevance, checks deadlines, "
        "and retrieves historical award data from USASpending.gov."
    ),
    instruction=BID_SCANNER_INSTRUCTION,
    tools=[
        FunctionTool(scan_for_opportunities),
        FunctionTool(get_opportunity_full_detail),
        FunctionTool(check_upcoming_deadlines),
        FunctionTool(research_award_history),
        FunctionTool(track_opportunity),
    ],
)
