"""
Chat page (GET) and JSON API (POST) for the LangGraph agent.
"""
from __future__ import annotations

import json
import logging

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from ai_agent.services.base_agent import BaseAgent

logger = logging.getLogger(__name__)


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def chat_view(request):
    if request.method == "GET":
        return render(request, "chat.html")

    try:
        body = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"reply": "", "error": "Invalid JSON body."}, status=400)

    message = body.get("message", "")
    if not isinstance(message, str):
        return JsonResponse({"reply": "", "error": "`message` must be a string."}, status=400)

    try:
        agent = BaseAgent()
        result = agent.run(message)
    except ValueError as e:
        return JsonResponse({"reply": "", "error": str(e)}, status=503)
    except Exception as e:
        logger.exception("Agent run failed")
        return JsonResponse({"reply": "", "error": "Agent failed. Try again later."}, status=500)

    return JsonResponse(
        {
            "reply": result.get("reply", ""),
            "error": result.get("error"),
            "tool_outputs": result.get("tool_outputs", []),
            "intermediate_steps": result.get("intermediate_steps", []),
        }
    )
