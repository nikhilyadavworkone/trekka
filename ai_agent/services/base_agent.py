"""
Reusable agent: wires LLM, tools, and compiled LangGraph; exposes a simple `run` API.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from ai_agent.llm.llm_factory import get_chat_model
from ai_agent.services.graph_builder import build_agent_graph
from ai_agent.tools.tool_registry import get_registered_tools


def _tool_call_name_and_args(tc: Any) -> tuple[str, Any]:
    if isinstance(tc, dict):
        return (
            str(tc.get("name") or ""),
            tc.get("args") if "args" in tc else tc.get("arguments"),
        )
    return (getattr(tc, "name", "") or "", getattr(tc, "args", None))


DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Use the provided tools when they help answer accurately; "
    "otherwise reply directly and concisely."
)


class BaseAgent:
    """
    Provider-agnostic agent. Pass a custom LLM/tools for tests or DI;
    defaults read from environment via `get_llm_provider` / `get_registered_tools`.
    """

    def __init__(
        self,
        *,
        llm: BaseChatModel | None = None,
        tools: Sequence[BaseTool] | None = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    ) -> None:
        self._tools: list[BaseTool] = list(tools if tools is not None else get_registered_tools())
        base_llm = llm if llm is not None else get_chat_model()
        self._llm = base_llm.bind_tools(self._tools)
        self._system_prompt = system_prompt
        self._graph = build_agent_graph(self._llm, self._tools)

    @property
    def graph(self):
        return self._graph

    def run(self, user_message: str) -> dict[str, Any]:
        """
        Run one user turn. Returns assistant text plus optional structured fields.

        Structure:
          - reply: str — final assistant message content
          - tool_outputs: list[dict] — tool name/args/output extracted from messages
          - intermediate_steps: list[str] — short labels for tool rounds
        """
        text = (user_message or "").strip()
        if not text:
            return {"reply": "", "tool_outputs": [], "intermediate_steps": [], "error": None}

        initial: dict[str, Any] = {
            "messages": [
                SystemMessage(content=self._system_prompt),
                HumanMessage(content=text),
            ],
            "intermediate_steps": [],
            "tool_outputs": [],
        }
        final_state = self._graph.invoke(initial)
        return self._format_result(final_state)

    @staticmethod
    def _format_result(final_state: dict[str, Any]) -> dict[str, Any]:
        messages: Sequence[BaseMessage] = final_state.get("messages") or []
        tool_outputs: list[dict[str, Any]] = []
        steps: list[str] = []

        for m in messages:
            if isinstance(m, AIMessage) and m.tool_calls:
                for tc in m.tool_calls:
                    name, args = _tool_call_name_and_args(tc)
                    steps.append(f"tool_call:{name}")
                    tool_outputs.append({"name": name, "args": args, "output": None})
            if isinstance(m, ToolMessage):
                steps.append(f"tool_result:{m.name}")
                if tool_outputs:
                    # Match last pending tool call without output
                    for row in reversed(tool_outputs):
                        if row.get("output") is None and row.get("name") == m.name:
                            row["output"] = m.content
                            break

        reply = ""
        for m in reversed(list(messages)):
            if isinstance(m, AIMessage) and (m.content or "").strip():
                reply = str(m.content)
                break

        return {
            "reply": reply,
            "tool_outputs": tool_outputs,
            "intermediate_steps": steps,
            "error": None,
        }
