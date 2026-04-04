"""
Constructs the LangGraph: LLM node → (tools | end) → loop.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from ai_agent.schemas.state import AgentState


def build_agent_graph(
    llm: BaseChatModel,
    tools: Sequence[BaseTool],
) -> Callable[[dict], dict]:
    """
    Build and compile a tool-calling ReAct-style graph.

    Injected `llm` should already include tool schemas via `bind_tools(tools)`.
    """
    tool_node = ToolNode(list(tools))

    def call_model(state: AgentState) -> dict:
        messages: Sequence[BaseMessage] = state["messages"]
        response = llm.invoke(messages)
        if not isinstance(response, AIMessage):
            response = AIMessage(content=getattr(response, "content", str(response)))
        return {"messages": [response]}

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", tool_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", "__end__": END},
    )
    graph.add_edge("tools", "agent")
    return graph.compile()
