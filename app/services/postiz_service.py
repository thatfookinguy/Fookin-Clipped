"""Postiz publishing bridge.

Postiz (gitroomhq/postiz-app, AGPL-3.0) runs as its own service — we talk to
it over its public API, we do not embed its code. Works with Postiz Cloud or a
self-hosted instance: set POSTIZ_API_URL + POSTIZ_API_KEY in .env.

Flow: upload clip media -> create/schedule post on chosen channels.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from loguru import logger

from config.settings import settings


class PostizNotConfigured(RuntimeError):
    pass


class PostizService:
    def __init__(self):
        self.base = (settings.POSTIZ_API_URL or "").rstrip("/")
        self.key = settings.POSTIZ_API_KEY or ""

    @property
    def configured(self) -> bool:
        return bool(self.base and self.key)

    def _headers(self) -> Dict[str, str]:
        if not self.configured:
            raise PostizNotConfigured(
                "Set POSTIZ_API_URL and POSTIZ_API_KEY in the engine .env "
                "(Postiz Cloud: Settings -> Public API; self-hosted: your instance URL)."
            )
        return {"Authorization": self.key}

    async def list_integrations(self) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{self.base}/public/v1/integrations", headers=self._headers())
            r.raise_for_status()
            return r.json()

    async def upload_media(self, path: Path) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=300) as client:
            with open(path, "rb") as fh:
                r = await client.post(
                    f"{self.base}/public/v1/upload",
                    headers=self._headers(),
                    files={"file": (path.name, fh, "video/mp4")},
                )
            r.raise_for_status()
            return r.json()

    async def schedule_post(
        self,
        integration_ids: List[str],
        caption: str,
        media: Optional[Dict[str, Any]] = None,
        schedule_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a draft/scheduled post across channels via Postiz public API."""
        posts = []
        for iid in integration_ids:
            posts.append({
                "integration": {"id": iid},
                "value": [{
                    "content": caption,
                    "image": [media] if media else [],
                }],
                "settings": {"__type": "generic"},
            })
        payload = {
            "type": "schedule" if schedule_at else "draft",
            "date": schedule_at,
            "shortLink": False,
            "tags": [],
            "posts": posts,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{self.base}/public/v1/posts",
                headers={**self._headers(), "Content-Type": "application/json"},
                json=payload,
            )
            r.raise_for_status()
            logger.info("Postiz post created for %s channels", len(integration_ids))
            return r.json()

    async def publish_clip(
        self,
        clip_path: Path,
        caption: str,
        integration_ids: Optional[List[str]] = None,
        schedule_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not integration_ids:
            integrations = await self.list_integrations()
            integration_ids = [i["id"] for i in integrations if not i.get("disabled")]
        if not integration_ids:
            raise RuntimeError("No Postiz channels connected yet — connect them in Postiz first.")
        media = await self.upload_media(clip_path)
        return await self.schedule_post(integration_ids, caption, media, schedule_at)


postiz_service = PostizService()
