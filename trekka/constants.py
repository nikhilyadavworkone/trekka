"""
Central defaults and config loaded from environment with fallbacks.

Copy variables to `.env` when deploying; missing keys use the defaults below.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# --- Django ---
SECRET_KEY_DEFAULT = "django-insecure-dev-only-change-with-DJANGO_SECRET_KEY"
DJANGO_SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", SECRET_KEY_DEFAULT)
DEBUG_DEFAULT = "true"
DEBUG = os.getenv("DEBUG", DEBUG_DEFAULT).lower() in ("1", "true", "yes")

_allowed = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost")
ALLOWED_HOSTS = [h.strip() for h in _allowed.split(",") if h.strip()]

# --- Neo4j ---
NEO4J_URI_DEFAULT = "bolt://127.0.0.1:7687"
NEO4J_USER_DEFAULT = "neo4j"
NEO4J_PASSWORD_DEFAULT = "neo4j"

def _env_str(key: str, default: str) -> str:
    v = os.getenv(key, default)
    return (v or default).strip()


NEO4J_URI = _env_str("NEO4J_URI", NEO4J_URI_DEFAULT)
NEO4J_USER = _env_str("NEO4J_USER", NEO4J_USER_DEFAULT)
NEO4J_PASSWORD = _env_str("NEO4J_PASSWORD", NEO4J_PASSWORD_DEFAULT)
