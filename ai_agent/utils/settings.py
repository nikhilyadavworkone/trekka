"""
Environment-backed settings for the AI agent app.

Relies on `trekka.constants` loading `.env` at process start.
"""
from __future__ import annotations

import os

# Re-use project dotenv load
from trekka import constants as project_constants  # noqa: F401 — ensures env is loaded


def _env_str(key: str, default: str = "") -> str:
    v = os.getenv(key, default)
    return (v or default).strip()


GROQ_API_KEY: str = _env_str("GROQ_API_KEY")
LLM_PROVIDER: str = _env_str("LLM_PROVIDER", "groq").lower()
GROQ_MODEL: str = _env_str("GROQ_MODEL", "llama-3.3-70b-versatile")
