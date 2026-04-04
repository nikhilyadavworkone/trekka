"""
Abstract LLM provider — keeps agent code independent of vendor SDKs.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.language_models.chat_models import BaseChatModel


class BaseChatModelProvider(ABC):
    """Returns a LangChain-compatible chat model for binding tools and invocation."""

    @abstractmethod
    def get_chat_model(self) -> BaseChatModel:
        """Build and return a configured `BaseChatModel` instance."""
