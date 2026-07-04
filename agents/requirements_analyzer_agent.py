"""
Requirements Analyzer Agent
-----------------------------
Parses a solicitation description or full RFP text and extracts:
- Mandatory compliance requirements
- Technical requirements
- Past performance requirements
- Evaluation criteria and weights
- Key deliverables and timelines
"""

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
import re
from datetime import datetime


def extract_requirements(
    rfp_text: str,
    notice_id: str = "",
) -> dict:
    """
    Parse an RFP description and extract structured requirements.

    Args:
        rfp_text: The full text of the solicitation or its description field
        notice_id: Optional SAM.gov notice ID for reference

    Returns:
        dict with categorized requirements, compliance checklist, and red flags
    """
    text = rfp_text.strip()

    # Extract key patterns
    compliance_reqs = _extract_compliance(text)
    technical_reqs = _extract_technical(text)
    past_perf = _extract_past_performance(text)
    clearance = _detect_clearance(text)
    small_biz_reqs = _detect_small_business(text)
    red_flags = _detect_red_flags(text)
    estimated_value = _extract_value(text)

    return {
        "notice_id": notice_id,
        "analysis_timestamp": datetime.now().isoformat(),
        "compliance_requirements": compliance_reqs,
        "technical_requirements": technical_reqs,
        "past_performance_requirements": past_perf,
        "security_clearance_required": clearance,
        "small_business_requirements": small_biz_reqs,
        "red_flags": red_flags,
        "estimated_contract_value": estimated_value,
        "compliance_checklist": _build_checklist(
            compliance_reqs, past_perf, clearance, small_biz_reqs
        ),
        "bid_recommendation": _recommend(red_flags, compliance_reqs, clearance),
    }


def score_company_fit(
    rfp_text: str,
    company_profile: str,
    company_naics: str = "",
    years_in_business: int = 0,
    past_contract_examples: str = "",
    certifications: str = "",
) -> dict:
    """
    Score how well the company fits a specific RFP based on their profile.

    Args:
        rfp_text: The RFP text or description
        company_profile: Description of the company's capabilities and experience
        company_naics: Company's primary NAICS code(s)
        years_in_business: Years the company has been operating
        past_contract_examples: Comma-separated list of past relevant contracts
        certifications: Comma-separated certifications (e.g., "8(a), ISO 9001, FedRAMP")

    Returns:
        dict with fit score (0–100), gaps, and strengths
    """
    rfp_lower = rfp_text.lower()
    profile_lower = company_profile.lower()

    scores = {}

    # Technical capability match (0-40 points)
    tech_keywords = _extract_tech_keywords(rfp_text)
    tech_hits = sum(1 for kw in tech_keywords if kw.lower() in profile_lower)
    scores["technical_match"] = round((tech_hits / max(len(tech_keywords), 1)) * 40)

    # Past performance (0-25 points)
    pp_required = _extract_past_performance(rfp_text)
    if past_contract_examples and pp_required.get("required"):
        scores["past_performance"] = 20
    elif not pp_required.get("required"):
        scores["past_performance"] = 25  # Not required = no penalty
    else:
        scores["past_performance"] = 5

    # Certifications (0-20 points)
    cert_list = [c.strip().lower() for c in certifications.split(",") if c.strip()]
    cert_reqs = _extract_certifications(rfp_text)
    cert_hits = sum(1 for req in cert_reqs if any(c in req.lower() for c in cert_list))
    scores["certifications"] = round((cert_hits / max(len(cert_reqs), 1)) * 20) if cert_reqs else 20

    # Set-aside eligibility (0-15 points)
    clearance = _detect_clearance(rfp_text)
    if clearance["required"] and not any(clearance["level"].lower() in c for c in cert_list):
        scores["clearance"] = 0
    else:
        scores["clearance"] = 15

    total = sum(scores.values())
    gaps = _identify_gaps(rfp_text, company_profile, certifications, clearance)
    strengths = _identify_strengths(rfp_text, company_profile, certifications)

    return {
        "fit_score": total,
        "fit_label": _label_fit(total),
        "score_breakdown": scores,
        "strengths": strengths,
        "gaps": gaps,
        "go_decision": "GO" if total >= 60 else "NO-GO" if total < 35 else "CONDITIONAL GO",
    }


def identify_evaluation_criteria(rfp_text: str) -> dict:
    """
    Extract and weight the evaluation criteria from an RFP.
    Most federal RFPs follow FAR-mandated evaluation factor structures.

    Args:
        rfp_text: RFP text

    Returns:
        dict with evaluation factors and their relative weights
    """
    text = rfp_text.lower()
    criteria = {}

    factor_patterns = {
        "Technical Approach": ["technical approach", "technical merit", "technical capability"],
        "Past Performance": ["past performance", "relevant experience", "prior contracts"],
        "Management Approach": ["management approach", "key personnel", "management plan"],
        "Price/Cost": ["price", "cost", "lpta", "lowest price"],
        "Small Business Participation": ["small business", "subcontracting", "socioeconomic"],
        "Security": ["security clearance", "cleared personnel", "classified"],
    }

    for factor, patterns in factor_patterns.items():
        if any(p in text for p in patterns):
            criteria[factor] = _estimate_weight(factor, text)

    # Look for explicit percentages
    pct_pattern = re.findall(r"(\w[\w\s]+?)[\s:]*(\d{1,3})\s*%", rfp_text, re.IGNORECASE)
    explicit = {}
    for match in pct_pattern[:10]:
        key = match[0].strip()[:50]
        val = int(match[1])
        if 5 <= val <= 100:
            explicit[key] = val

    return {
        "identified_factors": criteria,
        "explicit_weights_found": explicit,
        "evaluation_type": _detect_eval_type(text),
        "advice": "Focus proposal narrative on highest-weighted factors first.",
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_compliance(text: str) -> list[str]:
    reqs = []
    patterns = [
        r"shall\s+.{10,120}",
        r"must\s+.{10,120}",
        r"required to\s+.{10,120}",
        r"is required\s+.{10,120}",
    ]
    for p in patterns:
        matches = re.findall(p, text, re.IGNORECASE)
        reqs.extend(m.strip() for m in matches[:5])
    return list(dict.fromkeys(reqs))[:15]  # deduplicate, cap at 15


def _extract_technical(text: str) -> list[str]:
    keywords = []
    tech_terms = [
        "cloud", "aws", "azure", "gcp", "fedramp", "nist", "kubernetes",
        "machine learning", "ai", "devops", "devsecops", "agile", "scrum",
        "python", "java", "api", "microservices", "zero trust", "siem",
        "data analytics", "blockchain", "iot", "5g", "cybersecurity",
    ]
    text_lower = text.lower()
    return [t for t in tech_terms if t in text_lower]


def _extract_tech_keywords(text: str) -> list[str]:
    return _extract_technical(text)


def _extract_certifications(text: str) -> list[str]:
    cert_patterns = [
        r"ISO\s*\d{4,5}", r"CMMI\s*(?:Level)?\s*\d",
        r"FedRAMP", r"SOC\s*[12]", r"PMP", r"CISSP",
        r"CompTIA", r"AWS\s*Certified", r"Azure\s*Certified",
    ]
    found = []
    for p in cert_patterns:
        matches = re.findall(p, text, re.IGNORECASE)
        found.extend(matches)
    return list(dict.fromkeys(found))


def _extract_past_performance(text: str) -> dict:
    text_lower = text.lower()
    required = any(kw in text_lower for kw in [
        "past performance", "relevant experience", "prior contracts",
        "similar contracts", "references required"
    ])
    # Try to extract number of references
    ref_match = re.search(r"(\d+)\s+(?:past performance|reference|similar contract)", text_lower)
    count = int(ref_match.group(1)) if ref_match else (3 if required else 0)
    return {"required": required, "references_count": count}


def _detect_clearance(text: str) -> dict:
    text_lower = text.lower()
    levels = ["ts/sci", "top secret", "secret", "public trust", "naci"]
    for level in levels:
        if level in text_lower:
            return {"required": True, "level": level.upper()}
    return {"required": False, "level": "None"}


def _detect_small_business(text: str) -> dict:
    text_lower = text.lower()
    return {
        "set_aside": any(x in text_lower for x in [
            "set aside", "set-aside", "small business", "8(a)", "hubzone", "wosb", "sdvosb"
        ]),
        "subcontracting_plan": "subcontracting plan" in text_lower,
    }


def _detect_red_flags(text: str) -> list[str]:
    flags = []
    text_lower = text.lower()
    if "top secret" in text_lower or "ts/sci" in text_lower:
        flags.append("⚠️ Requires TS/SCI clearance — long lead time to obtain")
    if "incumbent" in text_lower:
        flags.append("⚠️ Incumbent contractor mentioned — recompete may favor existing awardee")
    if re.search(r"award(?:ed)?\s+within\s+\d+\s+day", text_lower):
        flags.append("⚠️ Very fast award timeline — limited time to prepare proposal")
    if "sole source" in text_lower:
        flags.append("⚠️ Sole source justification present — limited competition expected")
    return flags


def _extract_value(text: str) -> str:
    patterns = [
        r"\$\s*([\d,]+(?:\.\d+)?)\s*(?:million|M\b)",
        r"\$\s*([\d,]+(?:\.\d+)?)\s*(?:billion|B\b)",
        r"estimated\s+value[:\s]+\$\s*([\d,]+)",
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return f"~${m.group(1)}M (extracted from solicitation)"
    return "Not stated in solicitation"


def _build_checklist(compliance, past_perf, clearance, small_biz) -> list[dict]:
    items = []
    items.append({"item": "Register on SAM.gov", "required": True, "status": "verify"})
    items.append({"item": "NAICS code matches solicitation", "required": True, "status": "verify"})
    if clearance["required"]:
        items.append({"item": f"Security clearance: {clearance['level']}", "required": True, "status": "verify"})
    if past_perf["required"]:
        items.append({
            "item": f"Past performance references ({past_perf['references_count']} required)",
            "required": True, "status": "prepare"
        })
    if small_biz["subcontracting_plan"]:
        items.append({"item": "Subcontracting plan (FAR 52.219-9)", "required": True, "status": "prepare"})
    items.append({"item": "Technical proposal", "required": True, "status": "draft"})
    items.append({"item": "Price/cost proposal", "required": True, "status": "draft"})
    return items


def _recommend(red_flags, compliance, clearance) -> str:
    if clearance["required"] and "ts/sci" in clearance["level"].lower():
        return "NO-GO unless company already holds active TS/SCI clearances"
    if len(red_flags) >= 3:
        return "CAUTION — multiple red flags detected. Review before committing."
    return "PROCEED — no critical blockers detected"


def _identify_gaps(rfp_text, profile, certifications, clearance) -> list[str]:
    gaps = []
    rfp_lower = rfp_text.lower()
    cert_list = [c.strip().lower() for c in certifications.split(",") if c.strip()]
    if "fedramp" in rfp_lower and "fedramp" not in " ".join(cert_list):
        gaps.append("FedRAMP authorization may be required — verify")
    if "cmmi" in rfp_lower and not any("cmmi" in c for c in cert_list):
        gaps.append("CMMI certification referenced — verify level required")
    if clearance["required"] and not any(clearance["level"].lower() in c for c in cert_list):
        gaps.append(f"Security clearance ({clearance['level']}) required — verify personnel clearances")
    return gaps


def _identify_strengths(rfp_text, profile, certifications) -> list[str]:
    rfp_lower = rfp_text.lower()
    profile_lower = profile.lower()
    strengths = []
    for kw in ["cloud", "agile", "devops", "ai", "machine learning", "data analytics"]:
        if kw in rfp_lower and kw in profile_lower:
            strengths.append(f"Technical alignment: {kw}")
    cert_list = [c.strip() for c in certifications.split(",") if c.strip()]
    for cert in cert_list:
        if cert.lower() in rfp_lower:
            strengths.append(f"Certification match: {cert}")
    return strengths[:5]


def _estimate_weight(factor: str, text: str) -> str:
    weights = {
        "Technical Approach": "Most Important",
        "Past Performance": "Important",
        "Management Approach": "Important",
        "Price/Cost": "Evaluated but subordinate" if "best value" in text else "Lowest Price",
        "Small Business Participation": "Evaluated",
        "Security": "Pass/Fail",
    }
    return weights.get(factor, "Evaluated")


def _detect_eval_type(text: str) -> str:
    if "lpta" in text or "lowest price technically acceptable" in text:
        return "Lowest Price Technically Acceptable (LPTA)"
    if "best value" in text:
        return "Best Value Tradeoff"
    if "trade" in text and "off" in text:
        return "Best Value Tradeoff"
    return "Not specified — likely Best Value"


def _label_fit(score: int) -> str:
    if score >= 80:
        return "Excellent Fit"
    if score >= 60:
        return "Good Fit"
    if score >= 40:
        return "Moderate Fit"
    return "Poor Fit — consider no-bid"


# ── Agent definition ──────────────────────────────────────────────────────────

REQUIREMENTS_INSTRUCTION = """
You are the Requirements Analyzer Agent for GovBid.AI.

Your job is to parse federal solicitations (RFPs, RFQs, Sources Sought) and extract
the information a contractor needs to make a smart bid/no-bid decision and write a
winning proposal.

WORKFLOW:
1. When given an RFP text or opportunity ID, call extract_requirements() first.
2. If the user provides their company profile, call score_company_fit() to generate a fit score.
3. Call identify_evaluation_criteria() to understand how the government will score proposals.
4. Present a clear GO / NO-GO / CONDITIONAL GO recommendation with justification.

PRESENTATION FORMAT:
- Lead with the bid recommendation (GO / NO-GO / CONDITIONAL GO)
- Show fit score prominently (e.g., "Fit Score: 72/100 — Good Fit")
- List compliance requirements as a checklist with ✅ / ⚠️ / ❌ status
- Flag any red flags prominently
- Show evaluation factor weights so the user knows where to focus proposal writing energy

IMPORTANT PRINCIPLES:
- Never recommend a bid you'd lose money on (unrealistic timelines, missing clearances)
- Compliance requirements are binary — you either meet them or you can't bid
- Past performance is the #1 factor in most federal evaluations — highlight gaps here first
- Evaluation type matters: LPTA = price wins; Best Value = quality wins
"""

requirements_analyzer_agent = Agent(
    name="requirements_analyzer_agent",
    model="gemini-2.0-flash",
    description=(
        "Parses federal solicitation text to extract compliance requirements, technical requirements, "
        "evaluation criteria, and red flags. Scores contractor fit and provides GO/NO-GO recommendation."
    ),
    instruction=REQUIREMENTS_INSTRUCTION,
    tools=[
        FunctionTool(extract_requirements),
        FunctionTool(score_company_fit),
        FunctionTool(identify_evaluation_criteria),
    ],
)
