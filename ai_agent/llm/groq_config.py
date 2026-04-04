"""
Groq-backed chat model (LangChain `ChatGroq`).
"""
from __future__ import annotations

from langchain_groq import ChatGroq

from ai_agent.llm.base_llm import BaseChatModelProvider
from ai_agent.utils import settings as agent_settings


class GroqChatProvider(BaseChatModelProvider):
    """Creates a `ChatGroq` instance using `GROQ_API_KEY` from the environment."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> None:
        self._api_key = api_key or agent_settings.GROQ_API_KEY
        self._model = model or agent_settings.GROQ_MODEL
        self._temperature = temperature

    def get_chat_model(self):
        if not self._api_key:
            raise ValueError(
                "GROQ_API_KEY is not set. Add it to your environment or `.env` file."
            )
        return ChatGroq(
            api_key=self._api_key,
            model=self._model,
            temperature=self._temperature,
        )
