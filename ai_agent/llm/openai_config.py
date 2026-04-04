"""
Placeholder OpenAI provider for future use.

Wire `OPENAI_API_KEY` and set `LLM_PROVIDER=openai` when implementing.
"""
from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from ai_agent.llm.base_llm import BaseChatModelProvider


class OpenAIChatProvider(BaseChatModelProvider):
    """Not implemented — swap in `langchain_openai.ChatOpenAI` when ready."""

    def get_chat_model(self) -> BaseChatModel:
        raise NotImplementedError(
            "OpenAI provider is not configured yet. "
            "Install langchain-openai, set OPENAI_API_KEY, and implement OpenAIChatProvider."
        )
