"""Fookin Clipped engine services."""
from .llm_service import llm_service

try:
    from .ollama_service import ollama_service
except Exception:  # optional until full engine is present
    ollama_service = None

__all__ = ["llm_service", "ollama_service"]
