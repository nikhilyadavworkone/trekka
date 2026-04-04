"""
Central registry of tools passed to the LangGraph agent.
"""
from __future__ import annotations

from collections.abc import Sequence

from langchain_core.tools import BaseTool

from ai_agent.tools import tools as tool_impl


def get_registered_tools() -> Sequence[BaseTool]:
    """All tools available to the agent (order may affect prompt bias)."""
    return [tool_impl.calculate, tool_impl.search]
