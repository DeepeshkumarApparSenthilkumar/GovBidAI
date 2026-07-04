"""
Win Probability Agent
----------------------
Analyzes a specific opportunity and estimates the probability of winning
based on historical award patterns, competition signals, and company fit.
"""

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from tools.sam_api import get_agency_award_history
from tools.database import update_win_score
from datetime import datetime
import re


def estimate_win_probability(
    notice_id: str,
    agency: str,
    naics_code: str,
    set_aside_type: str,
    estimated_value_usd: float,
    company_fit_score: float,
    company_past_performance_count: int = 0,
    incumbent: bool = False,
    years_working_with_agency: int = 0,
) -> dict:
    """
    Estimate the probability of winning a specific contract opportunity.

    Args:
        notice_id: SAM.gov notice ID
        agency: Awarding agency (e.g., "DEPT OF DEFENSE > ARMY")
        naics_code: Opportunity's NAICS code
        set_aside_type: Set-aside type (e.g., "Total Small Business", "8(a)")
        estimated_value_usd: Estimated contract value in USD
        company_fit_score: Fit score from requirements_analyzer_agent (0-100)
        company_past_performance_count: Number of similar past contracts the company has
        incumbent: Is the company the current incumbent contractor?
        years_working_with_agency: Years of relationship with this agency

    Returns:
        dict with win probability percentage, key factors, and strategic recommendations
    """
    scores = {}

    # Base score from requirements fit (0-30 points)
    scores["requirements_fit"] = round(company_fit_score * 0.30)

    # Past performance (0-25 points) — #1 evaluation factor in most procurements
    if company_past_performance_count >= 3:
        scores["past_performance"] = 25
    elif company_past_performance_count == 2:
        scores["past_performance"] = 18
    elif company_past_performance_count == 1:
        scores["past_performance"] = 10
    else:
        scores["past_performance"] = 0

    # Incumbent advantage (0-20 points)
    if incumbent:
        scores["incumbent_advantage"] = 20
    elif years_working_with_agency >= 3:
        scores["agency_relationship"] = 10
    elif years_working_with_agency >= 1:
        scores["agency_relationship"] = 5
    else:
        scores["agency_relationship"] = 0

    # Contract size fit (0-15 points)
    if estimated_value_usd < 500_000:
        scores["size_fit"] = 15  # Very small — less competition
    elif estimated_value_usd < 5_000_000:
        scores["size_fit"] = 12  # Small — manageable competition
    elif estimated_value_usd < 25_000_000:
        scores["size_fit"] = 8
    else:
        scores["size_fit"] = 4  # Large — intense competition

    # Set-aside advantage (0-10 points)
    if "sole source" in set_aside_type.lower():
        scores["set_aside"] = 10  # Sole source = likely winner
    elif set_aside_type and set_aside_type != "None":
        scores["set_aside"] = 7  # Set-aside reduces eligible competition
    else:
        scores["set_aside"] = 3  # Full and open = maximum competition

    total = min(sum(scores.values()), 100)

    # Persist to DB
    try:
        update_win_score(notice_id, total)
    except Exception:
        pass

    factors = _build_factor_narrative(scores, incumbent, estimated_value_usd, set_aside_type)
    recommendations = _build_recommendations(total, scores, incumbent, company_past_performance_count)

    return {
        "notice_id": notice_id,
        "win_probability": f"{total}%",
        "probability_label": _label_probability(total),
        "score_breakdown": scores,
        "key_factors": factors,
        "strategic_recommendations": recommendations,
        "bid_threshold": "Generally worth pursuing if win probability > 25%",
        "analysis_timestamp": datetime.now().isoformat(),
    }


def compare_opportunities(notice_ids_and_scores: list[dict]) -> dict:
    """
    Compare multiple opportunities side-by-side to prioritize which to bid on.

    Args:
        notice_ids_and_scores: List of dicts with keys:
            - notice_id: str
            - title: str
            - win_probability: float (0-100)
            - estimated_value_usd: float
            - deadline: str (ISO date)
            - prep_days_needed: int (estimated days to write proposal)

    Returns:
        dict with ranked opportunities and bid/no-bid recommendations
    """
    if not notice_ids_and_scores:
        return {"error": "No opportunities provided to compare"}

    # Compute expected value = win_probability * estimated_value
    for opp in notice_ids_and_scores:
        prob = opp.get("win_probability", 0) / 100
        value = opp.get("estimated_value_usd", 0)
        opp["expected_value"] = round(prob * value)
        opp["ev_label"] = f"${opp['expected_value']:,.0f}"

    # Sort by expected value descending
    ranked = sorted(notice_ids_and_scores, key=lambda x: x["expected_value"], reverse=True)
    for i, opp in enumerate(ranked):
        opp["rank"] = i + 1
        opp["recommendation"] = "BID" if opp["win_probability"] >= 25 else "SKIP"

    return {
        "ranked_opportunities": ranked,
        "top_recommendation": ranked[0]["notice_id"] if ranked else None,
        "total_evaluated": len(ranked),
    }


def analyze_competition(naics_code: str, agency: str = "") -> dict:
    """
    Analyze the competitive landscape for a given NAICS code using
    historical USASpending.gov award data.

    Args:
        naics_code: NAICS code to analyze
        agency: Optional agency filter

    Returns:
        dict with historical winner analysis and competitive landscape summary
    """
    awards = get_agency_award_history(naics_code=naics_code, agency_name=agency, limit=20)
    if not awards:
        return {
            "naics_code": naics_code,
            "error": "No historical award data available from USASpending.gov",
            "tip": "Try searching SAM.gov for recent awards in this NAICS code",
        }

    # Count by recipient
    recipients: dict = {}
    total_value = 0
    for award in awards:
        name = award.get("Recipient Name", "Unknown")
        amount = award.get("Award Amount", 0) or 0
        recipients[name] = recipients.get(name, 0) + 1
        total_value += amount

    sorted_recipients = sorted(recipients.items(), key=lambda x: x[1], reverse=True)
    top_competitors = [{"company": r[0], "award_count": r[1]} for r in sorted_recipients[:5]]

    return {
        "naics_code": naics_code,
        "data_source": "USASpending.gov (live)",
        "awards_analyzed": len(awards),
        "total_value_analyzed": f"${total_value:,.0f}",
        "top_competitors": top_competitors,
        "market_concentration": _assess_concentration(sorted_recipients),
        "new_entrant_viability": _assess_new_entrant(sorted_recipients),
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _label_probability(score: int) -> str:
    if score >= 70: return "High Probability 🟢"
    if score >= 45: return "Moderate Probability 🟡"
    if score >= 25: return "Low Probability 🟠"
    return "Very Low Probability 🔴"


def _build_factor_narrative(scores: dict, incumbent: bool, value: float, set_aside: str) -> list[str]:
    factors = []
    if incumbent:
        factors.append("✅ Incumbent advantage — significant edge in past performance evaluation")
    if value < 1_000_000:
        factors.append("✅ Small contract value — reduced competition from large firms")
    if set_aside and "sole source" not in set_aside.lower() and set_aside != "None":
        factors.append(f"✅ Set-aside ({set_aside}) limits eligible offerors")
    if scores.get("past_performance", 0) == 0:
        factors.append("❌ No past performance — highest risk factor in federal evaluation")
    if value > 10_000_000:
        factors.append("⚠️ Large contract — expect 5-15+ qualified offerors")
    return factors


def _build_recommendations(total: int, scores: dict, incumbent: bool, pp_count: int) -> list[str]:
    recs = []
    if total < 25:
        recs.append("Consider no-bid — low probability of winning does not justify proposal cost")
    if scores.get("past_performance", 0) < 15:
        recs.append("Pursue teaming arrangement with company that has relevant past performance")
    if not incumbent:
        recs.append("Request debrief after any prior awards to understand agency preferences")
    if total >= 25:
        recs.append("Differentiate on technical approach — price alone rarely wins best-value")
    recs.append("Contact the Contracting Officer during Q&A period to clarify requirements")
    return recs


def _assess_concentration(recipients: list[tuple]) -> str:
    if not recipients:
        return "Unknown"
    top_share = recipients[0][1] / sum(r[1] for r in recipients) if recipients else 0
    if top_share > 0.5:
        return "Highly concentrated — one incumbent dominates"
    if top_share > 0.3:
        return "Moderately concentrated — 2-3 major players"
    return "Fragmented — many winners, good for new entrants"


def _assess_new_entrant(recipients: list[tuple]) -> str:
    unique = len(recipients)
    if unique > 10:
        return "Viable — many different winners suggest open competition"
    if unique > 5:
        return "Possible — some concentration but multiple award patterns"
    return "Difficult — market dominated by few established players"


# ── Agent definition ──────────────────────────────────────────────────────────

WIN_PROBABILITY_INSTRUCTION = """
You are the Win Probability Agent for GovBid.AI.

Your job is to help contractors make data-driven bid/no-bid decisions by estimating
the probability of winning specific contract opportunities.

WORKFLOW:
1. Gather inputs: ask for company fit score (from requirements_analyzer_agent), past performance
   count, incumbent status, and years of relationship with the agency.
2. Call estimate_win_probability() with these inputs.
3. If comparing multiple opportunities, call compare_opportunities() to prioritize.
4. Call analyze_competition() to show who has historically won in this NAICS code.

PRESENTATION:
- Show win probability as a percentage with a color-coded label
- Show expected value (probability × contract value) — this is the real decision metric
- Be honest: a 20% win probability on a $10M contract ($2M expected) beats
  a 60% probability on a $50K contract ($30K expected)
- Always show "Bid Cost Estimate" — writing a federal proposal costs $5K-$50K in staff time

IMPORTANT:
The industry benchmark for government contracting win rates is:
- Best-in-class firms: 35-50% win rate
- Average firms: 15-25% win rate
- New entrants: 5-15% win rate

A single win can pay for many losing proposals — help the user understand portfolio strategy.
"""

win_probability_agent = Agent(
    name="win_probability_agent",
    model="gemini-2.0-flash",
    description=(
        "Estimates win probability for specific contract opportunities based on company fit, "
        "past performance, incumbent status, and historical award patterns from USASpending.gov. "
        "Helps contractors make data-driven bid/no-bid decisions."
    ),
    instruction=WIN_PROBABILITY_INSTRUCTION,
    tools=[
        FunctionTool(estimate_win_probability),
        FunctionTool(compare_opportunities),
        FunctionTool(analyze_competition),
    ],
)
