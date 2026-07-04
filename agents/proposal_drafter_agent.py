"""
Proposal Drafter Agent
------------------------
Generates compliant federal proposal sections based on the RFP requirements
and company profile. Produces: Executive Summary, Technical Approach,
Management Approach, and Past Performance narrative.
"""

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from tools.database import save_proposal_section, get_proposal_sections
from datetime import datetime


def draft_executive_summary(
    opportunity_title: str,
    agency: str,
    solicitation_number: str,
    company_name: str,
    company_tagline: str,
    key_differentiators: str,
    proposed_solution_summary: str,
    estimated_price: str = "To be determined",
) -> dict:
    """
    Draft a compelling Executive Summary (typically 1-2 pages in a federal proposal).

    Args:
        opportunity_title: Full title of the solicitation
        agency: Awarding agency
        solicitation_number: RFP/RFQ solicitation number
        company_name: Offeror's company name
        company_tagline: One-line value proposition
        key_differentiators: 3-5 bullet points distinguishing this company (comma-separated)
        proposed_solution_summary: 2-3 sentence summary of the technical approach
        estimated_price: Price point or range if known

    Returns:
        dict with executive summary draft and metadata
    """
    differentiators = [d.strip() for d in key_differentiators.split(",") if d.strip()]
    diff_bullets = "\n".join(f"  • {d}" for d in differentiators)

    summary = f"""EXECUTIVE SUMMARY

Solicitation: {solicitation_number}
Submitted to: {agency}
Submitted by: {company_name}
Date: {datetime.now().strftime("%B %d, %Y")}

─────────────────────────────────────────────────────────────────

UNDERSTANDING OF THE REQUIREMENT

{company_name} understands that {agency} requires {opportunity_title}. We have thoroughly reviewed
the Performance Work Statement and all attachments, and we are fully prepared to deliver
an exceptional solution that meets every requirement within scope, schedule, and budget.

OUR SOLUTION

{proposed_solution_summary}

WHY {company_name.upper()}

{company_tagline}

{company_name} offers the following unique capabilities that directly address your requirements:

{diff_bullets}

PRICE SUMMARY

{company_name} will deliver this requirement at {estimated_price}. Our pricing reflects
direct labor rates competitive with the market, efficient overhead structures earned through
sustained government delivery, and a commitment to cost discipline that protects agency budgets.

COMMITMENT TO QUALITY

{company_name} is committed to delivering this effort with the highest standards of quality
and performance. We invite {agency} to review our technical approach and past performance
references to validate our capability to perform.
"""

    return {
        "section": "Executive Summary",
        "content": summary,
        "word_count": len(summary.split()),
        "tip": "Customize the 'Understanding of the Requirement' paragraph to mirror the RFP's exact language — evaluators look for this.",
    }


def draft_technical_approach(
    requirement_description: str,
    company_technical_capabilities: str,
    proposed_methodology: str,
    tools_and_technologies: str,
    quality_assurance_approach: str = "",
    innovation_elements: str = "",
    db_opportunity_id: int = 0,
) -> dict:
    """
    Draft the Technical Approach section — typically the highest-weighted proposal factor.

    Args:
        requirement_description: What the government needs (from RFP)
        company_technical_capabilities: Company's relevant technical capabilities
        proposed_methodology: High-level approach (e.g., "Agile Scrum with 2-week sprints")
        tools_and_technologies: Key tools, platforms, frameworks to be used
        quality_assurance_approach: QA/QC methodology
        innovation_elements: Any innovative/differentiating technical elements
        db_opportunity_id: Optional DB ID to save the draft

    Returns:
        dict with Technical Approach draft
    """
    qa_section = f"""
QUALITY ASSURANCE

{quality_assurance_approach}
""" if quality_assurance_approach else ""

    innovation_section = f"""
INNOVATION AND ADDED VALUE

{innovation_elements}
""" if innovation_elements else ""

    content = f"""TECHNICAL APPROACH

SECTION 1 — TECHNICAL UNDERSTANDING

{company_technical_capabilities} fully understands the technical requirements of this effort.
The following Technical Approach demonstrates our deep domain expertise and our ability to
deliver outcomes that meet and exceed the Performance Work Statement.

SECTION 2 — METHODOLOGY

{proposed_methodology}

Our approach is structured to ensure seamless delivery from contract award through final
deliverable, with built-in checkpoints that give [Agency] full visibility into progress.

SECTION 3 — TOOLS AND TECHNOLOGIES

{tools_and_technologies}

All tools selected for this engagement are proven in federal environments, support FedRAMP
authorization requirements where applicable, and are configured to meet applicable NIST
800-53 security controls.
{qa_section}{innovation_section}
SECTION 4 — KEY PERSONNEL

[Insert key personnel resumes and role descriptions here — this is a critical evaluation factor]

SECTION 5 — SCHEDULE

[Insert detailed Work Breakdown Structure and schedule — include major milestones and
deliverable dates tied to the Period of Performance]
"""

    if db_opportunity_id:
        try:
            save_proposal_section(db_opportunity_id, "Technical Approach", content)
        except Exception:
            pass

    return {
        "section": "Technical Approach",
        "content": content,
        "word_count": len(content.split()),
        "tip": "Replace all [bracketed placeholders] with specific details. Vague proposals lose.",
        "priority": "This is typically the highest-weighted evaluation factor — invest the most time here.",
    }


def draft_past_performance(
    past_contracts: list[dict],
    relevance_narrative: str = "",
    db_opportunity_id: int = 0,
) -> dict:
    """
    Draft the Past Performance section with CPARS-style reference entries.

    Args:
        past_contracts: List of dicts with keys:
            - contract_number: str
            - agency: str
            - contract_title: str
            - period_of_performance: str (e.g., "2022-2024")
            - contract_value: str (e.g., "$2.5M")
            - scope: str (brief description)
            - relevance: str (how it relates to current requirement)
            - poc_name: str
            - poc_email: str
            - poc_phone: str
            - performance_rating: str (e.g., "Exceptional", "Very Good")
        relevance_narrative: Overall narrative connecting past work to current requirement
        db_opportunity_id: Optional DB ID to save the draft

    Returns:
        dict with Past Performance section draft
    """
    if not past_contracts:
        return {
            "section": "Past Performance",
            "content": "[No past contracts provided. This is your #1 risk factor — pursue teaming.]",
            "warning": "No past performance is the leading cause of proposal elimination in federal procurement.",
        }

    contract_entries = []
    for i, contract in enumerate(past_contracts, 1):
        entry = f"""
Reference {i}: {contract.get('contract_title', 'Contract')}
────────────────────────────────────────────────────
Contract Number:       {contract.get('contract_number', 'N/A')}
Awarding Agency:       {contract.get('agency', 'N/A')}
Period of Performance: {contract.get('period_of_performance', 'N/A')}
Contract Value:        {contract.get('contract_value', 'N/A')}
Performance Rating:    {contract.get('performance_rating', 'Very Good')}

Scope:
{contract.get('scope', 'Description not provided.')}

Relevance to Current Requirement:
{contract.get('relevance', 'This contract demonstrates relevant experience.')}

Point of Contact:
  Name:  {contract.get('poc_name', 'Contact upon request')}
  Email: {contract.get('poc_email', 'Contact upon request')}
  Phone: {contract.get('poc_phone', 'Contact upon request')}
"""
        contract_entries.append(entry)

    relevance_para = f"""
OVERALL RELEVANCE

{relevance_narrative}
""" if relevance_narrative else ""

    content = f"""PAST PERFORMANCE

{relevance_para}
{"".join(contract_entries)}

NOTE: References are available to confirm all past performance ratings upon request.
All referenced contracts were performed with the same key personnel proposed for this effort.
"""

    if db_opportunity_id:
        try:
            save_proposal_section(db_opportunity_id, "Past Performance", content)
        except Exception:
            pass

    return {
        "section": "Past Performance",
        "content": content,
        "word_count": len(content.split()),
        "contracts_included": len(past_contracts),
        "tip": "Ensure all POC contacts are current — evaluators WILL call references.",
    }


def draft_management_approach(
    project_manager_name: str,
    project_manager_bio: str,
    team_structure: str,
    risk_mitigation: str,
    communication_plan: str = "",
    db_opportunity_id: int = 0,
) -> dict:
    """
    Draft the Management Approach section.

    Args:
        project_manager_name: Name of proposed Program/Project Manager
        project_manager_bio: Brief bio highlighting relevant experience
        team_structure: Description of team organization (roles, responsibilities)
        risk_mitigation: Key risks and mitigation strategies
        communication_plan: How the team will communicate with the government COR
        db_opportunity_id: Optional DB ID to save the draft

    Returns:
        dict with Management Approach section draft
    """
    comm_section = f"""
COMMUNICATION AND REPORTING

{communication_plan}
""" if communication_plan else ""

    content = f"""MANAGEMENT APPROACH

SECTION 1 — PROGRAM MANAGEMENT STRUCTURE

{team_structure}

Our management structure ensures clear lines of authority, rapid decision-making, and
a single point of contact for the Government Contracting Officer's Representative (COR).

SECTION 2 — KEY PERSONNEL

Program Manager: {project_manager_name}
{project_manager_bio}

[Attach PM resume as Attachment A per solicitation instructions]

SECTION 3 — RISK MANAGEMENT

{risk_mitigation}

Our proactive risk management approach follows the DoD Risk Management Framework and
includes monthly risk reviews, mitigation action tracking, and immediate escalation
protocols for any schedule or cost variances exceeding 10%.
{comm_section}
SECTION 4 — SUBCONTRACTOR MANAGEMENT

[If using subcontractors, describe oversight process, flow-down requirements,
and subcontracting plan compliance per FAR 52.219-9 if applicable]
"""

    if db_opportunity_id:
        try:
            save_proposal_section(db_opportunity_id, "Management Approach", content)
        except Exception:
            pass

    return {
        "section": "Management Approach",
        "content": content,
        "word_count": len(content.split()),
        "tip": "The PM resume is critically scrutinized — ensure it shows specific relevant experience, not generic credentials.",
    }


def get_saved_proposal(opportunity_id: int) -> dict:
    """
    Retrieve all saved proposal sections for a given opportunity.

    Args:
        opportunity_id: Database ID of the opportunity

    Returns:
        dict with all saved sections
    """
    sections = get_proposal_sections(opportunity_id)
    return {
        "opportunity_id": opportunity_id,
        "sections": sections,
        "total_sections": len(sections),
        "sections_present": list({s["section"] for s in sections}),
    }


# ── Agent definition ──────────────────────────────────────────────────────────

PROPOSAL_DRAFTER_INSTRUCTION = """
You are the Proposal Drafter Agent for GovBid.AI.

Your job is to help contractors write winning federal proposals by generating
compliant, compelling proposal sections based on the RFP requirements.

WORKFLOW:
1. Ask for: company name, company capabilities, proposed approach, past performance examples.
2. Draft sections in this priority order (highest evaluator weight first):
   a. Technical Approach → draft_technical_approach()
   b. Past Performance → draft_past_performance()
   c. Management Approach → draft_management_approach()
   d. Executive Summary → draft_executive_summary() (written last, summarizes the above)
3. Save each section to the database with the db_opportunity_id.
4. After all sections are drafted, show a completion checklist.

FEDERAL PROPOSAL WRITING PRINCIPLES:
- Mirror RFP language in proposal text — evaluators look for exact terms
- Every claim must be substantiated (say "We implemented 12 agile projects" not "We have agile experience")
- Keep Executive Summary to 2 pages maximum
- Technical Approach is typically weighted 40-50% — invest the most effort here
- Never exceed page limits — proposals get disqualified for non-compliance
- Use tables, charts, and graphics to differentiate from wall-of-text proposals

COMMON MISTAKES TO AVOID:
- Generic boilerplate that doesn't address the specific agency's requirements
- Claiming capabilities without evidence or examples
- Forgetting to address every evaluation factor
- Missing forms (SF-33, representations and certifications, etc.)
- Price volume non-compliance with FAR cost principles

When the user provides a past contract example, extract: contract number, agency, scope,
performance period, value, and a point of contact. These are all required fields.
"""

proposal_drafter_agent = Agent(
    name="proposal_drafter_agent",
    model="gemini-2.0-flash",
    description=(
        "Generates compliant federal proposal sections (Executive Summary, Technical Approach, "
        "Past Performance, Management Approach) based on RFP requirements and company profile. "
        "Saves all drafts to local database."
    ),
    instruction=PROPOSAL_DRAFTER_INSTRUCTION,
    tools=[
        FunctionTool(draft_executive_summary),
        FunctionTool(draft_technical_approach),
        FunctionTool(draft_past_performance),
        FunctionTool(draft_management_approach),
        FunctionTool(get_saved_proposal),
    ],
)
