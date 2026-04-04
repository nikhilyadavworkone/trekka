"""
LangGraph agent state: messages plus optional observability fields.

`messages` uses LangGraph's `add_messages` reducer for correct merging.
"""
from __future__ import annotations

from typing import Annotated, Any, Sequence, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """Graph state passed between nodes."""

    messages: Annotated[Sequence[BaseMessage], add_messages]
    """Conversation + tool messages (reducer merges updates)."""

    intermediate_steps: list[str]
    """High-level step labels for debugging or future UI (optional)."""

    tool_outputs: list[dict[str, Any]]
    """Structured records of tool invocations (optional; can be filled post-run)."""
