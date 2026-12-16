"""The MCP surface stays at exactly the four gate tools (constitution, art. 2).

The stdio handshake is exercised at runtime by the MCP client; these tests
lock the registration itself so an accidental widening of the MCP surface
fails CI before it ever reaches a run.
"""
from __future__ import annotations

import asyncio

from discovery_bank import server as bank_server

EXPECTED_TOOLS = (
    "archive_rejection",
    "check_duplicate_idea",
    "record_evidence",
    "score_candidate",
)


def test_mcp_surface_is_exactly_the_four_gate_tools():
    tools = asyncio.run(bank_server.mcp.list_tools())
    names = sorted(tool.name for tool in tools)
    assert names == sorted(EXPECTED_TOOLS)


def test_every_gate_tool_documents_its_contract():
    tools = asyncio.run(bank_server.mcp.list_tools())
    by_name = {tool.name: tool for tool in tools}
    for name in EXPECTED_TOOLS:
        assert by_name[name].description and by_name[name].description.strip(), (
            f"{name} must carry a docstring describing its gate contract"
        )


def test_score_candidate_surface_carries_successor_and_rationale():
    listed = asyncio.run(bank_server.mcp.list_tools())
    by_name = {tool.name: tool for tool in listed}
    properties = by_name["score_candidate"].inputSchema["properties"]
    assert "rescore_discovery_id" in properties
    assert "successor_of" in properties
    assert "scoring_rationale" in properties
