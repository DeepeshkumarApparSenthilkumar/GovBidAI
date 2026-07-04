"""
SAM.gov Opportunities API Client
"""
import os
import httpx
from datetime import datetime, timedelta
from typing import Optional

SAM_BASE = "https://api.sam.gov/opportunities/v2/search"
SPENDING_BASE = "https://api.usaspending.gov/api/v2"

PTYPE_LABELS = {
    "o": "Solicitation", "p": "Presolicitation", "r": "Sources Sought",
    "g": "Sale of Surplus Property", "s": "Special Notice",
    "k": "Combined Synopsis/Solicitation", "i": "Intent to Bundle",
    "a": "Award Notice", "u": "Justification and Authorization",
}

MOCK_OPPORTUNITIES = [
    {
        "noticeId": "MOCK-001",
        "title": "AI/ML Solutions for Logistics Optimization",
        "solicitationNumber": "W52P1J-26-R-0001",
        "fullParentPathName": "DEPT OF DEFENSE > ARMY > AMC",
        "naicsCode": "541512",
        "naicsDescription": "Computer Systems Design Services",
        "type": "Solicitation",
        "postedDate": "2026-06-15",
        "responseDeadLine": "2026-07-15T17:00:00-05:00",
        "setAside": "Total Small Business Set-Aside",
        "placeOfPerformance": {"city": {"name": "Fort Worth"}, "state": {"code": "TX"}},
        "description": "The Army seeks AI/ML solutions to optimize logistics supply chain operations including demand forecasting, route optimization, and inventory management.",
        "pointOfContact": [{"email": "jane.doe@army.mil", "fullName": "Jane Doe"}],
        "uiLink": "https://sam.gov/opp/MOCK-001/view",
        "estimatedValue": 4200000,
    },
    {
        "noticeId": "MOCK-002",
        "title": "Cybersecurity Risk Assessment Services - CISA",
        "solicitationNumber": "70RSAT26R00000001",
        "fullParentPathName": "DEPT OF HOMELAND SECURITY > CISA",
        "naicsCode": "541519",
        "naicsDescription": "Other Computer Related Services",
        "type": "Sources Sought",
        "postedDate": "2026-06-18",
        "responseDeadLine": "2026-07-05T12:00:00-05:00",
        "setAside": "8(a) Set-Aside",
        "placeOfPerformance": {"city": {"name": "Washington"}, "state": {"code": "DC"}},
        "description": "CISA is seeking contractors to perform cybersecurity risk assessments for critical infrastructure sectors including vulnerability scanning and penetration testing.",
        "pointOfContact": [{"email": "procurement@cisa.dhs.gov", "fullName": "John Smith"}],
        "uiLink": "https://sam.gov/opp/MOCK-002/view",
        "estimatedValue": 1800000,
    },
    {
        "noticeId": "MOCK-003",
        "title": "Data Analytics Platform Development and Maintenance",
        "solicitationNumber": "GS-35F-0026W",
        "fullParentPathName": "GENERAL SERVICES ADMINISTRATION > FAS",
        "naicsCode": "541511",
        "naicsDescription": "Custom Computer Programming Services",
        "type": "Solicitation",
        "postedDate": "2026-06-20",
        "responseDeadLine": "2026-07-20T17:00:00-05:00",
        "setAside": "HUBZone Set-Aside",
        "placeOfPerformance": {"city": {"name": "Washington"}, "state": {"code": "DC"}},
        "description": "GSA requires development and maintenance of a data analytics platform to aggregate, visualize, and report on federal acquisition spend across all civilian agencies.",
        "pointOfContact": [{"email": "gsa.acquisition@gsa.gov", "fullName": "Maria Garcia"}],
        "uiLink": "https://sam.gov/opp/MOCK-003/view",
        "estimatedValue": 6500000,
    },
    {
        "noticeId": "MOCK-004",
        "title": "Cloud Migration and DevSecOps Services",
        "solicitationNumber": "NNJ26001234R",
        "fullParentPathName": "NASA > JOHNSON SPACE CENTER",
        "naicsCode": "541512",
        "naicsDescription": "Computer Systems Design Services",
        "type": "Solicitation",
        "postedDate": "2026-06-10",
        "responseDeadLine": "2026-07-10T17:00:00-05:00",
        "setAside": "WOSB Set-Aside",
        "placeOfPerformance": {"city": {"name": "Houston"}, "state": {"code": "TX"}},
        "description": "NASA seeks experienced contractors to migrate legacy IT systems to FedRAMP-authorized cloud environments and implement DevSecOps pipelines across 5 mission-critical applications.",
        "pointOfContact": [{"email": "contracts@nasa.gov", "fullName": "Robert Chen"}],
        "uiLink": "https://sam.gov/opp/MOCK-004/view",
        "estimatedValue": 12000000,
    },
]


def _get_api_key() -> Optional[str]:
    return os.getenv("SAM_GOV_API_KEY")


def _normalize_opportunity(o: dict) -> dict:
    poc = o.get("pointOfContact") or []
    contact = poc[0] if poc else {}
    pop = o.get("placeOfPerformance") or {}
    city = pop.get("city", {}).get("name", "") if isinstance(pop.get("city"), dict) else ""
    state = pop.get("state", {}).get("code", "") if isinstance(pop.get("state"), dict) else ""
    location = f"{city}, {state}".strip(", ")
    return {
        "noticeId": o.get("noticeId") or o.get("id", ""),
        "title": o.get("title", ""),
        "solicitationNumber": o.get("solicitationNumber", ""),
        "agency": o.get("fullParentPathName", o.get("agency", "")),
        "naicsCode": o.get("naicsCode", ""),
        "naicsDescription": o.get("naicsDescription", ""),
        "type": PTYPE_LABELS.get(o.get("type", ""), o.get("type", "")),
        "setAside": o.get("typeOfSetAsideDescription", o.get("setAside", "None")),
        "postedDate": o.get("postedDate", ""),
        "responseDeadLine": o.get("responseDeadLine", ""),
        "description": o.get("description", ""),
        "estimatedValue": o.get("award", {}).get("amount") if o.get("award") else o.get("estimatedValue"),
        "location": location,
        "contactEmail": contact.get("email", ""),
        "contactName": contact.get("fullName", ""),
        "uiLink": o.get("uiLink", f"https://sam.gov/opp/{o.get('noticeId', '')}/view"),
    }


def _normalize_opportunities(raw: list) -> list:
    return [_normalize_opportunity(o) for o in raw]


def search_opportunities(
    keyword: str = "",
    naics_code: str = "",
    set_aside: str = "",
    days_posted: int = 30,
    limit: int = 10,
    active_only: bool = True,
) -> list:
    api_key = _get_api_key()
    if not api_key:
        results = _normalize_opportunities(MOCK_OPPORTUNITIES)
        if keyword:
            kw_lower = keyword.lower()
            results = [
                o for o in results
                if kw_lower in o["title"].lower() or kw_lower in o.get("description", "").lower()
            ]
        return results[:limit]

    posted_from = (datetime.now() - timedelta(days=days_posted)).strftime("%m/%d/%Y")
    posted_to = datetime.now().strftime("%m/%d/%Y")
    params = {
        "api_key": api_key, "limit": limit, "offset": 0,
        "postedFrom": posted_from, "postedTo": posted_to,
        "active": "Yes" if active_only else "No",
    }
    if keyword:
        params["keyword"] = keyword
    if naics_code:
        params["ncode"] = naics_code
    if set_aside:
        params["typeOfSetAsideDescription"] = set_aside

    try:
        with httpx.Client(timeout=30) as client:
            resp = client.get(SAM_BASE, params=params)
            resp.raise_for_status()
            data = resp.json()
            return _normalize_opportunities(data.get("opportunitiesData", []))
    except httpx.HTTPError as e:
        raise RuntimeError(f"SAM.gov API error: {e}") from e


def get_opportunity_detail(notice_id: str) -> dict:
    api_key = _get_api_key()
    if not api_key:
        normalized = _normalize_opportunities(MOCK_OPPORTUNITIES)
        for opp in normalized:
            if opp["noticeId"] == notice_id:
                return opp
        return {"error": f"Notice {notice_id} not found in mock data"}

    url = f"https://api.sam.gov/opportunities/v2/{notice_id}"
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.get(url, params={"api_key": api_key})
            resp.raise_for_status()
            return _normalize_opportunity(resp.json())
    except httpx.HTTPError as e:
        raise RuntimeError(f"SAM.gov detail API error: {e}") from e


def get_agency_award_history(
    agency_name: str = "",
    naics_code: str = "",
    limit: int = 10,
) -> list:
    url = f"{SPENDING_BASE}/search/spending_by_award/"
    payload = {
        "filters": {
            "time_period": [
                {
                    "start_date": (datetime.now() - timedelta(days=730)).strftime("%Y-%m-%d"),
                    "end_date": datetime.now().strftime("%Y-%m-%d"),
                }
            ],
            "award_type_codes": ["A", "B", "C", "D"],
        },
        "fields": [
            "Award ID", "Recipient Name", "Award Amount", "Start Date",
            "End Date", "Awarding Agency", "Description", "NAICS Code",
        ],
        "limit": limit,
        "page": 1,
        "sort": "Award Amount",
        "order": "desc",
    }
    if naics_code:
        payload["filters"]["naics_codes"] = [naics_code]

    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("results", [])
    except httpx.HTTPError:
        return []
