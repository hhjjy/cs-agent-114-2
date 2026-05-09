"""Verifier node — inspects recent tool results and records a verdict.

This is observational/audit only — the planner already handles tool failures
gracefully via the success/found fields tools return. The verifier writes a
verdict to AgentState so the demo UI can show it, and the architecture
matches the spec's planner → tools → verifier → planner loop.
"""
from __future__ import annotations

import json
import re

from langchain_core.messages import ToolMessage

from src.agent.state import AgentState


# A well-behaved tool returns a small structured dict. If the JSON content
# blows past this, something is off — likely an over-broad query, a buggy
# tool, or an attempt to flood the conversation context. F11 mitigation.
MAX_TOOL_RESULT_CHARS = 5000


def verifier(state: AgentState) -> dict:
    """Look at the most recent ToolMessages. Set verdict=fail if any indicate
    a precondition violation (e.g. order not found, refund disallowed)."""
    recent_tools = [m for m in state["messages"][-5:] if isinstance(m, ToolMessage)]
    for tm in recent_tools:
        content = str(tm.content)

        # Defense-in-depth: oversized tool results indicate either a leaky tool
        # or an abuse attempt. Tools should already cap their outputs; flag if
        # one slipped through.
        if len(content) > MAX_TOOL_RESULT_CHARS:
            return {
                "verifier_verdict": "fail",
                "verifier_reason": (
                    f"{tm.name}: tool result exceeded {MAX_TOOL_RESULT_CHARS} chars "
                    f"(got {len(content)})"
                ),
            }

        try:
            payload = json.loads(content)
        except (ValueError, TypeError):
            payload = {}

        if isinstance(payload, dict):
            if payload.get("found") is False:
                return {
                    "verifier_verdict": "fail",
                    "verifier_reason": (
                        f"{tm.name}: entity not found "
                        f"({payload.get('order_id') or payload.get('customer_id')})"
                    ),
                }
            if payload.get("success") is False:
                return {
                    "verifier_verdict": "fail",
                    "verifier_reason": f"{tm.name}: {payload.get('reason', 'precondition failed')}",
                }
        else:
            # Fallback regex if the tool returned non-dict JSON-ish content
            if re.search(r'"(found|success)":\s*false', content):
                return {
                    "verifier_verdict": "fail",
                    "verifier_reason": f"{tm.name}: tool reported failure",
                }
    return {"verifier_verdict": "pass", "verifier_reason": None}
