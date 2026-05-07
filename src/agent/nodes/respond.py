"""Respond node — for Phase 1, no-op passthrough. Verifier rewrites in Phase 4."""
from __future__ import annotations

from src.agent.state import AgentState


def respond(state: AgentState) -> dict:
    return {}
