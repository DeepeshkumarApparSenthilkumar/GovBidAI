"""
SAM.gov MCP Server
-------------------
Exposes SAM.gov and USASpending.gov as MCP tools for the GovBid agent system.

Transport: stdio (spawned as a subprocess by the ADK runner)

Tools exposed:
  - search_opportunities     Search live SAM.gov for contract opportunities
  - get_opportunity_detail   Fetch full details for a specific notice
  - get_award_history        Query USASpending.gov for historical award data
  - check_deadlines_today    Return opportunities with deadlines in the next N days

Run standalone (for testing):
  echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | python mcp_servers/sam_gov_mcp.py
"""

import asyncio
import json
import os
import sys

# Ensure repo root is on sys.path when spawned as subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import mcp.server.stdio
import mcp.types as types
from mcp.server import Server

from tools.sam_api import (
    search_opportunities,
    get_opportunity_detail,
    get_agency_award_history,
)
from tools.database import (
    save_opportunity,
    log_search,
    get_all_opportunities,
)
from datetime import datetime, timedelta

server = Server("sam-gov-mcp")


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="search_opportunities",
            description=(
                "Search SAM.gov for federal contract opportunities (RFPs, RFQs, Sources Sought). "
                "Returns live results filtered by keyword, NAICS code, and set-aside type. "
                "Falls back to realistic mock data if no SAM_GOV_API_KEY is configured."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Search keywords, e.g. 'AI machine learning' or 'cloud migration'",
                    },
                    "naics_code": {
                        "type": "string",
                        "description": "NAICS industry code, e.g. '541512' for IT systems design",
                    },
                    "set_aside": {
                        "type": "string",
                        "description": "Set-aside type, e.g. 'Total Small Business', '8(a)', 'HUBZone'",
                    },
                    "days_posted": {
                        "type": "integer",
                        "description": "Only return opportunities posted in the last N days (default 30)",
                        "default": 30,
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results to return (default 10)",
                        "default": 10,
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_opportunity_detail",
            description=(
                "Fetch the full details of a specific contract opportunity by its SAM.gov notice ID. "
                "Returns complete description, evaluation criteria, attachments list, and contact info."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "notice_id": {
                        "type": "string",
                        "description": "The SAM.gov notice ID (e.g. 'W52P1J-26-R-0001')",
                    },
                },
                "required": ["notice_id"],
            },
        ),
        types.Tool(
            name="get_award_history",
            description=(
                "Query USASpending.gov for historical contract award data — who won similar "
                "contracts, at what price, and from which agencies. No API key required. "
                "Use this to assess competition and calibrate pricing."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "naics_code": {
                        "type": "string",
                        "description": "NAICS code to search award history for",
                    },
                    "agency_name": {
                        "type": "string",
                        "description": "Filter by agency name",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results (default 10)",
                        "default": 10,
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="check_deadlines_today",
            description=(
                "Return all tracked opportunities with proposal deadlines within the next N days. "
                "Used to surface urgent action items."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "days_ahead": {
                        "type": "integer",
                        "description": "Look ahead window in days (default 7)",
                        "default": 7,
                    },
                },
                "required": [],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    try:
        if name == "search_opportunities":
            results = search_opportunities(
                keyword=arguments.get("keyword", ""),
                naics_code=arguments.get("naics_code", ""),
                set_aside=arguments.get("set_aside", ""),
                days_posted=arguments.get("days_posted", 30),
                limit=arguments.get("limit", 10),
            )
            # Auto-save to local DB
            for opp in results:
                try:
                    save_opportunity(opp)
                except Exception:
                    pass
            log_search(
                query=arguments.get("keyword", ""),
                naics_code=arguments.get("naics_code", ""),
                results_count=len(results),
            )
            return [types.TextContent(type="text", text=json.dumps(results, indent=2))]

        elif name == "get_opportunity_detail":
            detail = get_opportunity_detail(arguments["notice_id"])
            return [types.TextContent(type="text", text=json.dumps(detail, indent=2))]

        elif name == "get_award_history":
            awards = get_agency_award_history(
                agency_name=arguments.get("agency_name", ""),
                naics_code=arguments.get("naics_code", ""),
                limit=arguments.get("limit", 10),
            )
            return [types.TextContent(type="text", text=json.dumps(awards, indent=2))]

        elif name == "check_deadlines_today":
            days = arguments.get("days_ahead", 7)
            cutoff = (datetime.now() + timedelta(days=days)).isoformat()
            all_opps = get_all_opportunities()
            upcoming = [
                o for o in all_opps
                if o.get("deadline") and o["deadline"] <= cutoff
                and o.get("status") not in ("submitted", "no_bid", "lost")
            ]
            upcoming.sort(key=lambda x: x.get("deadline", ""))
            return [types.TextContent(type="text", text=json.dumps(upcoming, indent=2))]

        else:
            return [types.TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}))]

    except Exception as e:
        return [types.TextContent(type="text", text=json.dumps({"error": str(e)}))]


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
