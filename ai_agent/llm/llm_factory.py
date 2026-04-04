"""
Selects the active chat model from `LLM_PROVIDER` (dependency injection friendly).
"""
from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from ai_agent.llm.base_llm import BaseChatModelProvider
from ai_agent.llm.groq_config import GroqChatProvider
from ai_agent.llm.openai_config import OpenAIChatProvider
from ai_agent.utils import settings as agent_settings


def get_llm_provider() -> BaseChatModelProvider:
    provider = agent_settings.LLM_PROVIDER
    if provider == "groq":
        return GroqChatProvider()
    if provider in ("openai", "azure_openai"):
        return OpenAIChatProvider()
    raise ValueError(
        f"Unsupported LLM_PROVIDER={provider!r}. "
        "Use 'groq' or extend llm_factory.get_llm_provider()."
    )


def get_chat_model() -> BaseChatModel:
    """Convenience: default provider from env → `BaseChatModel`."""
    return get_llm_provider().get_chat_model()
