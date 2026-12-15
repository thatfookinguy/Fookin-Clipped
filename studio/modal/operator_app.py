"""
Fookin Clipped Operator on Modal — OpenRouter (or rules fallback).
Deploy: modal deploy modal/operator_app.py
Secret: modal secret create openrouter OPENROUTER_API_KEY=sk-or-v1-...
Set MX_MODAL_URL to the web endpoint for mx-api-server.mjs.
Bedrock not required.
"""

from __future__ import annotations

import os
from typing import Any

import modal

app = modal.App("marketxyn-operator")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("fastapi", "httpx", "pydantic")
)

SYSTEM = """You are Frank, the Fookin Clipped desk operator.
Help the owner ship affiliate ads, clips, captions, and digital products.
Be concise and action-oriented. When relevant, name the studio to open:
Ad Pack, Clip pack, Publish hub, Digital products, Story & video, Page studio, Offer vault.
"""


def route_studio(message: str) -> str:
    lower = (message or "").lower()
    if any(k in lower for k in ("youtube", "youtu.be", "tiktok", "clip", "short")):
        return "clips"
    if any(k in lower for k in ("publish", "caption", "instagram", "reddit", "pinterest")):
        return "publish"
    if any(k in lower for k in ("coloring", "ebook", "digital product", "guide", "checklist")):
        return "products"
    if any(k in lower for k in ("script", "storyboard", "story", "voiceover")):
        return "video"
    if any(k in lower for k in ("landing", "webpage", "squeeze", "sales page")):
        return "web"
    return "affiliate"


async def call_openrouter(message: str, history: list) -> str:
    import httpx

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return ""

    model = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.2-3b-instruct")
    base = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")

    messages = [{"role": "system", "content": SYSTEM}]
    for h in (history or [])[-8:]:
        role = h.get("role") if isinstance(h, dict) else None
        content = h.get("content") if isinstance(h, dict) else None
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": str(content)[:4000]})
    messages.append({"role": "user", "content": message[:6000]})

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            f"{base}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://marketxyn.studio",
                "X-Title": "Fookin Clipped Operator",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": 0.6,
                "max_tokens": 800,
            },
        )
        r.raise_for_status()
        data = r.json()
        return (data["choices"][0]["message"]["content"] or "").strip()


@app.function(
    image=image,
    timeout=90,
    secrets=[modal.Secret.from_name("openrouter", required=False)],
)
@modal.web_endpoint(method="POST")
async def operator(payload: dict[str, Any]) -> dict[str, Any]:
    message = (payload.get("message") or payload.get("text") or "").strip()
    history = payload.get("history") or []
    studio = route_studio(message)

    reply = ""
    backend = "rules"
    try:
        reply = await call_openrouter(message, history)
        if reply:
            backend = "openrouter"
    except Exception as e:
        reply = ""
        backend = f"openrouter_error:{e}"

    if not reply:
        reply = (
            f"Operator online (Modal rules). Suggested studio: **{studio}**. "
            "Add OPENROUTER_API_KEY to the Modal secret `openrouter` for full answers. "
            f"You said: {message[:200]}"
        )
        backend = "rules"

    return {
        "reply": reply,
        "actions": [{"type": "navigate", "studio": studio}],
        "meta": {"backend": backend, "studio": studio},
    }


@app.local_entrypoint()
def main() -> None:
    print("Deploy: modal deploy modal/operator_app.py")
    print("Secret: modal secret create openrouter OPENROUTER_API_KEY=sk-or-v1-...")
    print("Then set MX_MODAL_URL on the API server.")
