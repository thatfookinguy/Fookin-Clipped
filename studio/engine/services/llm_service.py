"""
Fookin Clipped Engine LLM service — provider-routed text generation.

Providers:
  - ollama      local generate API
  - openrouter  OpenRouter chat completions API

Bedrock is intentionally not required.
"""

from __future__ import annotations

from typing import Optional, List, Dict, Any
import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings


class LLMService:
    def __init__(self):
        self.provider = (settings.LLM_PROVIDER or "ollama").lower().strip()

    @property
    def model_name(self) -> str:
        if self.provider == "openrouter":
            return settings.OPENROUTER_MODEL
        return settings.OLLAMA_MODEL

    async def is_available(self) -> bool:
        if self.provider == "openrouter":
            return bool(settings.OPENROUTER_API_KEY)
        try:
            base = settings.OLLAMA_BASE_URL.rstrip("/")
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{base}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> List[str]:
        if self.provider == "openrouter":
            if not settings.OPENROUTER_API_KEY:
                return []
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.get(
                        f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/models",
                        headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                    )
                    if resp.status_code != 200:
                        return [settings.OPENROUTER_MODEL]
                    data = resp.json()
                    return [m.get("id") for m in data.get("data", []) if m.get("id")]
            except Exception as e:
                logger.warning(f"OpenRouter list models failed: {e}")
                return [settings.OPENROUTER_MODEL]

        try:
            base = settings.OLLAMA_BASE_URL.rstrip("/")
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{base}/api/tags")
                if resp.status_code == 200:
                    return [m["name"] for m in resp.json().get("models", [])]
        except Exception as e:
            logger.warning(f"Ollama list models failed: {e}")
        return []

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def generate(self, prompt: str, system: Optional[str] = None) -> str:
        if self.provider == "openrouter":
            return await self._generate_openrouter(prompt, system)
        return await self._generate_ollama(prompt, system)

    async def _generate_ollama(self, prompt: str, system: Optional[str] = None) -> str:
        base = settings.OLLAMA_BASE_URL.rstrip("/")
        payload: Dict[str, Any] = {
            "model": settings.OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": settings.OLLAMA_TEMPERATURE,
                "num_predict": settings.OLLAMA_MAX_TOKENS,
            },
        }
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
            resp = await client.post(f"{base}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = (data.get("response") or "").strip()
            logger.debug(f"Ollama generate ok model={settings.OLLAMA_MODEL} chars={len(text)}")
            return text

    async def _generate_openrouter(self, prompt: str, system: Optional[str] = None) -> str:
        if not settings.OPENROUTER_API_KEY:
            raise RuntimeError("OPENROUTER_API_KEY is not set")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://marketxyn-engine.local",
            "X-Title": "Fookin Clipped Engine",
        }
        payload = {
            "model": settings.OPENROUTER_MODEL,
            "messages": messages,
            "temperature": settings.OLLAMA_TEMPERATURE,
            "max_tokens": settings.OLLAMA_MAX_TOKENS,
        }

        url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code >= 400:
                raise RuntimeError(f"OpenRouter error {resp.status_code}: {resp.text[:500]}")
            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError(f"OpenRouter empty choices: {data}")
            message = choices[0].get("message") or {}
            text = (message.get("content") or "").strip()
            usage = data.get("usage") or {}
            logger.info(
                f"OpenRouter generate ok model={settings.OPENROUTER_MODEL} "
                f"tokens={usage.get('total_tokens', '?')} chars={len(text)}"
            )
            return text


llm_service = LLMService()
