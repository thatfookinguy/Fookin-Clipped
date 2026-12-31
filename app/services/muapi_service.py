"""MuAPI provider — optional image/video generation backend.

MuAPI is a unified submit-then-poll media API (the backend behind the
MIT Open-Generative-AI studio): POST /api/v1/{model} with an x-api-key
header returns a request_id; poll /api/v1/predictions/{id}/result until
status is completed/failed; outputs carry the generated file URL(s).

This module only calls the API — it never logs or returns the key.
Without MUAPI_API_KEY every call fails honestly instead of faking output.
Model endpoints are configurable because MuAPI's catalog changes often;
defaults verified against MuAPI docs 2026-12-31:
  image: flux-schnell-image (prompt, width/height divisible by 64)
  video: kling-4.0-text-to-video (prompt, duration, resolution, aspect_ratio)
"""
from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from loguru import logger

from config.settings import settings

_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class MuAPIError(RuntimeError):
    pass


def configured() -> bool:
    return bool((getattr(settings, "MUAPI_API_KEY", "") or "").strip())


def _require_key() -> str:
    key = (getattr(settings, "MUAPI_API_KEY", "") or "").strip()
    if not key:
        raise MuAPIError(
            "MuAPI is not configured: set MUAPI_API_KEY in the engine .env "
            "(server only, never chat/repo) and restart the engine.")
    return key


def validate_model(model: str) -> str:
    model = (model or "").strip().strip("/")
    if not _MODEL_RE.match(model) or ".." in model:
        raise MuAPIError(f"Invalid MuAPI model name: {model!r}")
    return model


def _base() -> str:
    return (getattr(settings, "MUAPI_BASE_URL", "") or
            "https://api.muapi.ai/api/v1").rstrip("/")


def _headers() -> Dict[str, str]:
    return {"x-api-key": _require_key(), "Content-Type": "application/json"}


def extract_output_url(data: Any) -> Optional[str]:
    """Find first http(s) output URL in MuAPI's varied result shapes."""
    if isinstance(data, str):
        return data if data.startswith(("http://", "https://")) else None
    if isinstance(data, list):
        for item in data:
            url = extract_output_url(item)
            if url:
                return url
        return None
    if isinstance(data, dict):
        for key in ("outputs", "output", "url", "image_url", "video_url",
                    "result", "data"):
            if key in data:
                url = extract_output_url(data[key])
                if url:
                    return url
    return None


class MuAPIClient:
    def __init__(self, transport: Optional[httpx.AsyncBaseTransport] = None,
                 poll_interval: Optional[float] = None,
                 poll_timeout: Optional[float] = None):
        self.transport = transport
        self.poll_interval = (settings.MUAPI_POLL_INTERVAL_SECONDS
                              if poll_interval is None else poll_interval)
        self.poll_timeout = (settings.MUAPI_POLL_TIMEOUT_SECONDS
                             if poll_timeout is None else poll_timeout)

    def _client(self, timeout: float = 60.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout, transport=self.transport,
                                 trust_env=False)

    async def submit(self, model: str, payload: Dict[str, Any]) -> str:
        model = validate_model(model)
        async with self._client() as client:
            resp = await client.post(f"{_base()}/{model}",
                                     headers=_headers(), json=payload)
        if resp.status_code >= 400:
            raise MuAPIError(f"MuAPI {model} submit failed "
                             f"({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        request_id = (data.get("request_id") or data.get("id") or
                      (data.get("data") or {}).get("request_id"))
        if not request_id:
            # Some models may complete synchronously with outputs inline.
            url = extract_output_url(data)
            if url:
                return f"inline:{url}"
            raise MuAPIError(f"MuAPI {model} returned no request_id: {str(data)[:300]}")
        return str(request_id)

    async def poll(self, request_id: str) -> Dict[str, Any]:
        if request_id.startswith("inline:"):
            return {"status": "completed", "outputs": [request_id[7:]]}
        deadline = time.monotonic() + self.poll_timeout
        while True:
            async with self._client() as client:
                resp = await client.get(
                    f"{_base()}/predictions/{request_id}/result",
                    headers=_headers())
            if resp.status_code >= 400:
                raise MuAPIError(f"MuAPI poll failed ({resp.status_code}): "
                                 f"{resp.text[:300]}")
            data = resp.json()
            status = str(data.get("status") or
                         (data.get("data") or {}).get("status") or "").lower()
            if status in ("completed", "complete", "succeeded", "success", "done"):
                return data
            if status in ("failed", "failure", "error", "cancelled", "canceled"):
                detail = (data.get("error") or data.get("message") or
                          str(data)[:300])
                raise MuAPIError(f"MuAPI generation failed: {detail}")
            if time.monotonic() >= deadline:
                raise MuAPIError(
                    f"MuAPI generation timed out after {self.poll_timeout:.0f}s "
                    f"(request_id={request_id}); it may still finish on MuAPI.")
            await asyncio.sleep(self.poll_interval)

    async def generate_to_file(self, model: str, payload: Dict[str, Any],
                               output_path: Path) -> Path:
        request_id = await self.submit(model, payload)
        logger.info(f"MuAPI {model} submitted request_id={request_id}")
        result = await self.poll(request_id)
        url = extract_output_url(result)
        if not url:
            raise MuAPIError(f"MuAPI completed without an output URL: "
                             f"{str(result)[:300]}")
        async with self._client(timeout=300.0) as client:
            # No x-api-key on the CDN download.
            resp = await client.get(url, follow_redirects=True)
        if resp.status_code >= 400 or not resp.content:
            raise MuAPIError(f"MuAPI output download failed ({resp.status_code})")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(resp.content)
        logger.info(f"MuAPI {model} saved {output_path.name} "
                    f"({len(resp.content)} bytes)")
        return output_path


def _round64(value: int) -> int:
    return max(128, min(2048, int(round(value / 64.0)) * 64))


async def generate_image(prompt: str, output_path: Path,
                         size: Optional[str] = None,
                         model: Optional[str] = None,
                         client: Optional[MuAPIClient] = None) -> Path:
    model = validate_model(model or settings.MUAPI_IMAGE_MODEL)
    width, height = 1088, 1920  # Fookin HD vertical, divisible by 64
    if size and "x" in str(size):
        try:
            w, h = map(int, str(size).lower().split("x", 1))
            width, height = _round64(w), _round64(h)
        except ValueError:
            pass
    payload: Dict[str, Any] = {"prompt": prompt[:3000], "width": width,
                               "height": height, "num_images": 1}
    # Models other than flux-schnell may reject width/height; MuAPI schemas
    # are per-model, so non-default models get prompt + aspect only.
    if "flux-schnell" not in model:
        aspect = "9:16" if height > width else "16:9" if width > height else "1:1"
        payload = {"prompt": prompt[:5000], "aspect_ratio": aspect}
    return await (client or MuAPIClient()).generate_to_file(
        model, payload, Path(output_path))


async def generate_video(prompt: str, output_path: Path,
                         duration: float = 5.0,
                         resolution: str = "1080x1920",
                         model: Optional[str] = None,
                         client: Optional[MuAPIClient] = None) -> Path:
    model = validate_model(model or settings.MUAPI_VIDEO_MODEL)
    aspect = "9:16"
    res_label = "1080p"
    try:
        w, h = map(int, str(resolution).lower().split("x", 1))
        aspect = "9:16" if h > w else "16:9" if w > h else "1:1"
        res_label = "1080p" if max(w, h) >= 1600 else "720p"
    except (ValueError, AttributeError):
        pass
    payload: Dict[str, Any] = {
        "prompt": prompt[:8000],
        "duration": max(3, min(30, int(round(duration or 5)))),
        "aspect_ratio": aspect,
    }
    # Resolution field exists on kling-4.0 family; other models may reject
    # unknown fields, so only send it where documented.
    if model.startswith("kling-4"):
        payload["resolution"] = res_label
    return await (client or MuAPIClient()).generate_to_file(
        model, payload, Path(output_path))


async def generate_lipsync(prompt: str, output_path: Path,
                           model: Optional[str] = None,
                           image_url: Optional[str] = None,
                           video_url: Optional[str] = None,
                           audio_url: Optional[str] = None,
                           client: Optional[MuAPIClient] = None) -> Path:
    """Lipsync/avatar: face image or video + audio -> talking video.

    Field names are the common MuAPI convention (image_url/video_url/
    audio_url); per-model schemas vary, so a provider rejection is
    surfaced honestly by submit() rather than hidden.
    """
    if not audio_url:
        raise MuAPIError("lipsync needs an audio_url")
    if not image_url and not video_url:
        raise MuAPIError("lipsync needs an image_url or video_url")
    model = validate_model(model or "sync-lipsync")
    payload: Dict[str, Any] = {"audio_url": audio_url}
    if image_url:
        payload["image_url"] = image_url
    if video_url:
        payload["video_url"] = video_url
    if prompt and prompt.strip() and prompt.strip() != "talking avatar":
        payload["prompt"] = prompt[:2000]
    return await (client or MuAPIClient()).generate_to_file(
        model, payload, Path(output_path))


def public_status() -> Dict[str, Any]:
    return {
        "provider": "muapi",
        "configured": configured(),
        "image_model": settings.MUAPI_IMAGE_MODEL,
        "video_model": settings.MUAPI_VIDEO_MODEL,
        "note": ("Ready." if configured() else
                 "Set MUAPI_API_KEY in engine .env and restart to enable."),
    }


# ── Generation jobs (file-backed, like coloring books) ─────────────
def jobs_dir() -> Path:
    d = Path(settings.OUTPUT_DIR) / "generated"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save(meta: Dict[str, Any]) -> None:
    (jobs_dir() / f"{meta['id']}.json").write_text(json.dumps(meta))


def load_job(job_id: str) -> Optional[Dict[str, Any]]:
    if not re.fullmatch(r"[a-f0-9]{32}", job_id or ""):
        return None
    p = jobs_dir() / f"{job_id}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except (ValueError, OSError):
        return None


def public_job(meta: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: meta.get(k) for k in
           ("id", "kind", "model", "status", "error", "created_at",
            "quality", "orientation")}
    if meta.get("status") == "done":
        out["file_url"] = f"/generate/{meta['id']}/file"
    return out


async def _run_job(meta: Dict[str, Any], prompt: str, duration: float,
                   inputs: Optional[Dict[str, Any]] = None) -> None:
    try:
        meta["status"] = "generating"; _save(meta)
        from services import house_style, prompt_enhancer as pe
        kind = meta["kind"]
        final = prompt
        if kind == "lipsync":
            out = jobs_dir() / f"{meta['id']}.mp4"
            await generate_lipsync(prompt, out, model=meta["model"],
                                   **(inputs or {}))
            meta["file"] = out.name
            meta["status"] = "done"; _save(meta)
            return
        if pe.enabled():
            final = pe.enhance_sync(prompt, kind=kind, style="fookin_hd",
                                    provider="kling" if kind == "video"
                                    else "generic")
        params = house_style.provider_params("muapi", meta.get("quality"),
                                             meta.get("orientation"))
        ext = "mp4" if kind in ("video", "lipsync") else "png"
        out = jobs_dir() / f"{meta['id']}.{ext}"
        if kind == "video":
            await generate_video(final, out, duration=duration,
                                 resolution=params["resolution"],
                                 model=meta["model"])
        else:
            await generate_image(final, out, size=params["resolution"],
                                 model=meta["model"])
        meta["file"] = out.name
        meta["status"] = "done"; _save(meta)
    except Exception as e:  # honest failure, never fake success
        logger.warning(f"MuAPI job {meta['id']} failed: {e}")
        meta["status"] = "failed"; meta["error"] = str(e)[:400]; _save(meta)


def create_job(kind: str, prompt: str, model: Optional[str] = None,
               duration: float = 5.0, quality: Optional[str] = None,
               orientation: Optional[str] = None,
               user_id: Optional[str] = None,
               inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    _require_key()
    if kind not in ("image", "video", "lipsync"):
        raise MuAPIError("kind must be image, video or lipsync")
    if kind == "lipsync":
        inputs = inputs or {}
        if not inputs.get("audio_url"):
            raise MuAPIError("lipsync needs an audio_url")
        if not inputs.get("image_url") and not inputs.get("video_url"):
            raise MuAPIError("lipsync needs an image_url or video_url")
    default = (settings.MUAPI_VIDEO_MODEL if kind == "video"
               else "sync-lipsync" if kind == "lipsync"
               else settings.MUAPI_IMAGE_MODEL)
    meta = {
        "id": uuid.uuid4().hex, "kind": kind,
        "model": validate_model(model or default),
        "status": "queued", "error": None, "file": None,
        "quality": quality, "orientation": orientation,
        "user_id": user_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    _save(meta)
    asyncio.get_event_loop().create_task(_run_job(meta, prompt, duration, inputs))
    return meta
