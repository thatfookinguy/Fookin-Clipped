"""Support chat: answers ONLY from support_knowledge.json.

OpenRouter rewrite/answer when OPENROUTER_API_KEY is set (grounded in the
knowledge file, instructed never to promise unavailable features); keyword
FAQ fallback otherwise / on any error. No knowledge = honest fallback +
support email. Never invents pricing or availability.
"""
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from loguru import logger

from config.settings import settings

_KNOWLEDGE_PATH = Path(__file__).resolve().parent.parent / "support_knowledge.json"
_cache: Dict[str, Any] = {}


def knowledge() -> Dict[str, Any]:
    if not _cache:
        _cache.update(json.loads(_KNOWLEDGE_PATH.read_text(encoding="utf-8")))
    return _cache


def _score(message: str, faq: Dict[str, Any]) -> int:
    text = " " + re.sub(r"[^a-z0-9% ]", " ", message.lower()) + " "
    score = 0
    for kw in faq.get("keywords", []):
        if kw.lower() in text:
            score += 4 if " " in kw else 3
    for word in re.findall(r"[a-z]{4,}", faq.get("question", "").lower()):
        if word in ("what","does","how","many","much","your","with","from","this","that","there","have","work","works"):
            continue
        if f" {word} " in text:
            score += 1
    return score


def faq_answer(message: str) -> Dict[str, Any]:
    kb = knowledge()
    ranked = sorted(kb["faqs"], key=lambda f: _score(message, f), reverse=True)
    if ranked and _score(message, ranked[0]) >= 1:
        top = ranked[0]
        return {"answer": top["answer"], "source": "faq", "matched": top["id"],
                "support_email": kb["support_email"]}
    return {"answer": kb["fallback"], "source": "fallback", "matched": None,
            "support_email": kb["support_email"]}


async def answer(message: str, history: List[Dict[str, str]] | None = None) -> Dict[str, Any]:
    message = (message or "").strip()[:1000]
    if len(message) < 2:
        raise ValueError("message is required")
    base = faq_answer(message)
    if not getattr(settings, "OPENROUTER_API_KEY", None):
        return base
    try:
        from services.llm_service import llm_service
        kb = knowledge()
        system = (
            f"You are the support assistant for {kb['product']} ({kb['site']}). "
            "Answer ONLY from the knowledge below. If it isn't covered, say you "
            f"don't know and give {kb['support_email']}. Never invent prices, "
            "features, discounts or availability. Hard limits you must respect: "
            + " ".join(kb["honest_limits"])
            + "\n\nKNOWLEDGE:\n"
            + "\n".join(f"Q: {f['question']}\nA: {f['answer']}" for f in kb["faqs"])
            + "\n\nKeep it short, friendly, plain text. No markdown tables."
        )
        text = await llm_service._generate_openrouter(message, system)
        text = (text or "").strip()
        if len(text) < 10:
            return base
        return {"answer": text[:2000], "source": "openrouter",
                "matched": base["matched"], "support_email": kb["support_email"]}
    except Exception as e:  # never break support on LLM failure
        logger.warning(f"Support chat OpenRouter failed, FAQ fallback: {e}")
        return base
