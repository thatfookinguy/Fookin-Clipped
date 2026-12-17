"""
Fookin Clipped social publishing

Flow:
  1. Connect accounts (store platform tokens) — POST /social/accounts
  2. Queue publish for a completed clip — POST /publish (status=pending)
  3. Human approval — POST /publish/{id}/approve
  4. Execute upload via platform API — auto if PUBLISH_AUTO_AFTER_APPROVE=true

Platforms: facebook (Page Reels), instagram (Reels), tiktok (Direct Post).
Requires developer apps + tokens; dry-run mode when credentials missing.
"""

from __future__ import annotations

import asyncio
import mimetypes
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from loguru import logger

from config.settings import settings
from core.database import (
    create_publish_record,
    get_job,
    get_publish_record,
    get_social_account,
    list_social_accounts,
    update_publish_record,
    upsert_social_account,
)


class PublishingService:
    def account_public(self, acct) -> Dict[str, Any]:
        return {
            "id": acct.id,
            "platform": acct.platform,
            "label": acct.label,
            "external_id": acct.external_id,
            "enabled": acct.enabled,
            "token_expires_at": acct.token_expires_at.isoformat()
            if acct.token_expires_at
            else None,
            "has_token": bool(acct.access_token),
            "meta": acct.meta_json or {},
        }

    async def connect_account(
        self,
        platform: str,
        access_token: str,
        external_id: Optional[str] = None,
        label: Optional[str] = None,
        refresh_token: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
        account_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        platform = platform.lower().strip()
        if platform not in ("facebook", "instagram", "tiktok", "youtube", "x"):
            raise ValueError("platform must be facebook|instagram|tiktok|youtube|x")
        if not access_token:
            raise ValueError("access_token required")

        data = {
            "id": account_id or str(uuid.uuid4()),
            "platform": platform,
            "label": label or f"{platform} account",
            "external_id": external_id,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "meta_json": meta or {},
            "enabled": True,
            "updated_at": datetime.utcnow(),
        }
        if not account_id:
            data["created_at"] = datetime.utcnow()
        acct = await upsert_social_account(data)
        logger.info(f"Social account connected: {platform} {acct.id}")
        return self.account_public(acct)

    async def list_accounts(self, platform: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = await list_social_accounts(platform)
        return [self.account_public(a) for a in rows]

    async def queue_publish(
        self,
        job_id: str,
        account_id: str,
        caption: Optional[str] = None,
        video_path: Optional[str] = None,
        auto_approve: bool = False,
        schedule_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        job = await get_job(job_id)
        if not job:
            raise ValueError("job not found")
        if job.status != "completed":
            raise ValueError("job must be completed before publish")
        acct = await get_social_account(account_id)
        if not acct or not acct.enabled:
            raise ValueError("social account not found or disabled")

        path = video_path or job.video_path
        if not path or not Path(path).exists():
            raise ValueError("video file missing — finish clipping/production first")

        # Prefer vertical social file when available
        square = Path(path).with_name(Path(path).stem + "_square.mp4")
        if acct.platform in ("tiktok", "instagram", "facebook"):
            # vertical is default job.video_path from clipping
            pass

        # Build caption from package if not provided
        if not caption:
            meta = job.metadata_json or {}
            pkg = meta.get("package") or {}
            title = pkg.get("title") or job.title or ""
            desc = pkg.get("description") or ""
            tags = pkg.get("hashtags") or []
            tag_str = " ".join(f"#{t.lstrip('#')}" for t in tags[:12])
            caption = f"{title}\n\n{desc}\n\n{tag_str}".strip()

        status = "scheduled" if schedule_at else ("approved" if auto_approve else "pending")
        rec = await create_publish_record(
            {
                "id": str(uuid.uuid4()),
                "job_id": job_id,
                "account_id": account_id,
                "platform": acct.platform,
                "status": status,
                "caption": caption,
                "video_path": str(path),
                "approved_at": datetime.utcnow() if auto_approve else None,
                "meta_json": {"schedule_at": schedule_at} if schedule_at else {},
            }
        )
        result = self._pub_public(rec)

        if not schedule_at and auto_approve and getattr(settings, "PUBLISH_AUTO_AFTER_APPROVE", True):
            result = await self.execute_publish(rec.id)
        return result

    async def approve(self, publish_id: str, execute: bool = True) -> Dict[str, Any]:
        rec = await get_publish_record(publish_id)
        if not rec:
            raise ValueError("publish record not found")
        if rec.status in ("published", "publishing"):
            return self._pub_public(rec)
        await update_publish_record(
            publish_id,
            {"status": "approved", "approved_at": datetime.utcnow()},
        )
        if execute and getattr(settings, "PUBLISH_AUTO_AFTER_APPROVE", True):
            return await self.execute_publish(publish_id)
        rec = await get_publish_record(publish_id)
        return self._pub_public(rec)

    async def reject(self, publish_id: str, reason: str = "") -> Dict[str, Any]:
        rec = await update_publish_record(
            publish_id,
            {
                "status": "rejected",
                "error_message": reason or "rejected by operator",
            },
        )
        if not rec:
            raise ValueError("publish record not found")
        return self._pub_public(rec)

    async def execute_publish(self, publish_id: str) -> Dict[str, Any]:
        rec = await get_publish_record(publish_id)
        if not rec:
            raise ValueError("publish record not found")
        if rec.status not in ("approved", "pending", "failed"):
            if rec.status == "published":
                return self._pub_public(rec)
        if rec.status == "pending":
            raise ValueError("publish must be approved before execute")

        acct = await get_social_account(rec.account_id)
        if not acct:
            raise ValueError("account missing")

        await update_publish_record(publish_id, {"status": "publishing", "error_message": None})
        video = Path(rec.video_path)

        try:
            if getattr(settings, "PUBLISH_DRY_RUN", False) or not acct.access_token:
                # Safe mode: simulate success
                logger.warning(
                    f"Publish dry-run or missing token for {acct.platform} — not calling remote API"
                )
                result = {
                    "external_post_id": f"dryrun-{publish_id[:8]}",
                    "external_url": None,
                    "dry_run": True,
                }
            elif acct.platform == "facebook":
                result = await self._publish_facebook(acct, video, rec.caption or "")
            elif acct.platform == "instagram":
                result = await self._publish_instagram(acct, video, rec.caption or "")
            elif acct.platform == "tiktok":
                result = await self._publish_tiktok(acct, video, rec.caption or "")
            elif acct.platform == "youtube":
                result = await self._publish_youtube(acct, video, rec.caption or "")
            elif acct.platform == "x":
                result = await self._publish_x(acct, video, rec.caption or "")
            else:
                raise ValueError(f"unsupported platform {acct.platform}")

            updated = await update_publish_record(
                publish_id,
                {
                    "status": "published",
                    "published_at": datetime.utcnow(),
                    "external_post_id": result.get("external_post_id"),
                    "external_url": result.get("external_url"),
                    "meta_json": {**(rec.meta_json or {}), "result": result},
                },
            )
            logger.success(
                f"Published {publish_id} → {acct.platform} {result.get('external_post_id')}"
            )
            return self._pub_public(updated)
        except Exception as e:
            logger.exception(f"Publish failed {publish_id}: {e}")
            updated = await update_publish_record(
                publish_id,
                {"status": "failed", "error_message": str(e)[:1000]},
            )
            return self._pub_public(updated)

    def _pub_public(self, rec) -> Dict[str, Any]:
        return {
            "id": rec.id,
            "job_id": rec.job_id,
            "account_id": rec.account_id,
            "platform": rec.platform,
            "status": rec.status,
            "caption": rec.caption,
            "video_path": rec.video_path,
            "external_post_id": rec.external_post_id,
            "external_url": rec.external_url,
            "error_message": rec.error_message,
            "approved_at": rec.approved_at.isoformat() if rec.approved_at else None,
            "published_at": rec.published_at.isoformat() if rec.published_at else None,
            "created_at": rec.created_at.isoformat() if rec.created_at else None,
            "schedule_at": (rec.meta_json or {}).get("schedule_at"),
        }

    async def run_scheduler_once(self) -> int:
        """Publish every scheduled record whose time has come. Returns count."""
        from core.database import list_publish_records
        now = datetime.utcnow().isoformat()
        fired = 0
        for rec in await list_publish_records(limit=200):
            if rec.status != "scheduled":
                continue
            when = (rec.meta_json or {}).get("schedule_at") or ""
            if when and when <= now:
                logger.info(f"Scheduler firing {rec.id} ({rec.platform})")
                await self.execute_publish(rec.id)
                fired += 1
        return fired

    async def scheduler_loop(self, interval: int = 60):
        while True:
            try:
                await self.run_scheduler_once()
            except Exception as e:
                logger.warning(f"Scheduler tick failed: {e}")
            await asyncio.sleep(interval)

    # ── Facebook Page Reel / video ────────────────────────────────
    async def _publish_facebook(self, acct, video: Path, caption: str) -> Dict[str, Any]:
        """
        Upload video to a Facebook Page.
        Requires: Page access token + page id in external_id.
        Graph API: POST /{page-id}/videos
        """
        page_id = acct.external_id
        if not page_id:
            raise RuntimeError("facebook account requires external_id = Page ID")
        token = acct.access_token
        url = f"https://graph.facebook.com/v21.0/{page_id}/videos"
        mime = mimetypes.guess_type(str(video))[0] or "video/mp4"

        async with httpx.AsyncClient(timeout=600.0) as client:
            with open(video, "rb") as f:
                resp = await client.post(
                    url,
                    data={
                        "access_token": token,
                        "description": caption[:5000],
                        "published": "true",
                    },
                    files={"source": (video.name, f, mime)},
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"Facebook API {resp.status_code}: {resp.text[:600]}")
            data = resp.json()
            vid = data.get("id")
            return {
                "external_post_id": vid,
                "external_url": f"https://www.facebook.com/{vid}" if vid else None,
                "raw": data,
            }

    # ── Instagram Reels (via Graph) ───────────────────────────────
    async def _publish_instagram(self, acct, video: Path, caption: str) -> Dict[str, Any]:
        """
        Instagram Reels publish requires a publicly accessible video URL
        for the container phase. When AWS S3 is configured we upload first;
        otherwise raise a clear error.

        Flow:
          1) Host video (S3 or CDN)
          2) POST /{ig-user-id}/media  media_type=REELS video_url=...
          3) POST /{ig-user-id}/media_publish creation_id=...
        """
        ig_user_id = acct.external_id
        if not ig_user_id:
            raise RuntimeError("instagram account requires external_id = IG User ID")
        token = acct.access_token

        public_url = await self._host_video_public(video)
        if not public_url:
            raise RuntimeError(
                "Instagram Reels need a public HTTPS video URL. "
                "Set AWS_S3_OUTPUT_BUCKET and AWS credentials so Fookin Clipped can host the file, "
                "or pass a pre-hosted URL in account meta.public_base_url."
            )

        async with httpx.AsyncClient(timeout=300.0) as client:
            create = await client.post(
                f"https://graph.facebook.com/v21.0/{ig_user_id}/media",
                data={
                    "access_token": token,
                    "media_type": "REELS",
                    "video_url": public_url,
                    "caption": caption[:2200],
                    "share_to_feed": "true",
                },
            )
            if create.status_code >= 400:
                raise RuntimeError(f"IG container error {create.status_code}: {create.text[:600]}")
            creation_id = create.json().get("id")
            if not creation_id:
                raise RuntimeError(f"IG container missing id: {create.text[:400]}")

            # Poll container until FINISHED
            for _ in range(60):
                st = await client.get(
                    f"https://graph.facebook.com/v21.0/{creation_id}",
                    params={
                        "access_token": token,
                        "fields": "status_code,status",
                    },
                )
                body = st.json()
                code = (body.get("status_code") or "").upper()
                if code == "FINISHED":
                    break
                if code == "ERROR":
                    raise RuntimeError(f"IG container failed: {body}")
                await asyncio.sleep(5)
            else:
                raise RuntimeError("IG container processing timeout")

            pub = await client.post(
                f"https://graph.facebook.com/v21.0/{ig_user_id}/media_publish",
                data={"access_token": token, "creation_id": creation_id},
            )
            if pub.status_code >= 400:
                raise RuntimeError(f"IG publish error {pub.status_code}: {pub.text[:600]}")
            media_id = pub.json().get("id")
            return {
                "external_post_id": media_id,
                "external_url": f"https://www.instagram.com/reel/{media_id}/" if media_id else None,
                "container_id": creation_id,
                "video_url": public_url,
            }

    # ── TikTok Content Posting API (Direct Post) ──────────────────
    async def _publish_tiktok(self, acct, video: Path, caption: str) -> Dict[str, Any]:
        """
        TikTok Content Posting API — FILE_UPLOAD flow.
        Requires app with video.publish scope and user access token.
        Docs: https://developers.tiktok.com/
        """
        token = acct.access_token
        size = video.stat().st_size
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        }

        async with httpx.AsyncClient(timeout=600.0) as client:
            # 1) Init upload
            init_body = {
                "post_info": {
                    "title": caption[:150],
                    "privacy_level": getattr(
                        settings, "TIKTOK_PRIVACY_LEVEL", "SELF_ONLY"
                    ),
                    "disable_duet": False,
                    "disable_comment": False,
                    "disable_stitch": False,
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": size,
                    "total_chunk_count": 1,
                },
            }
            # Creator inbox vs direct post endpoints differ by product;
            # use the common open API host.
            init = await client.post(
                "https://open.tiktokapis.com/v2/post/publish/video/init/",
                headers=headers,
                json=init_body,
            )
            if init.status_code >= 400:
                raise RuntimeError(f"TikTok init {init.status_code}: {init.text[:600]}")
            init_data = init.json().get("data") or {}
            upload_url = init_data.get("upload_url")
            publish_id = init_data.get("publish_id")
            if not upload_url:
                raise RuntimeError(f"TikTok init missing upload_url: {init.text[:500]}")

            # 2) Upload binary
            with open(video, "rb") as f:
                up_headers = {
                    "Content-Type": "video/mp4",
                    "Content-Length": str(size),
                    "Content-Range": f"bytes 0-{size - 1}/{size}",
                }
                up = await client.put(upload_url, content=f.read(), headers=up_headers)
            if up.status_code >= 400:
                raise RuntimeError(f"TikTok upload {up.status_code}: {up.text[:500]}")

            return {
                "external_post_id": publish_id,
                "external_url": None,
                "note": "TikTok processes asynchronously; check creator inbox / status API",
            }

    async def _publish_youtube(self, acct, video: Path, caption: str) -> Dict[str, Any]:
        """YouTube Shorts via resumable upload. access_token = OAuth2 token
        (scope youtube.upload). Title = first caption line + #Shorts."""
        title = (caption.strip().splitlines() or ["Clip"])[0][:95]
        if "#shorts" not in title.lower():
            title = f"{title} #Shorts"[:100]
        meta = {"snippet": {"title": title, "description": caption[:4900],
                            "categoryId": "22"},
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
        async with httpx.AsyncClient(timeout=600) as client:
            r = await client.post(
                "https://www.googleapis.com/upload/youtube/v3/videos"
                "?uploadType=resumable&part=snippet,status",
                headers={"Authorization": f"Bearer {acct.access_token}",
                         "Content-Type": "application/json",
                         "X-Upload-Content-Type": "video/mp4",
                         "X-Upload-Content-Length": str(video.stat().st_size)},
                json=meta)
            r.raise_for_status()
            session_url = r.headers["Location"]
            up = await client.put(session_url, content=video.read_bytes(),
                                  headers={"Content-Type": "video/mp4"})
            up.raise_for_status()
            vid = up.json().get("id")
        return {"external_post_id": vid,
                "external_url": f"https://youtube.com/shorts/{vid}" if vid else None}

    async def _publish_x(self, acct, video: Path, caption: str) -> Dict[str, Any]:
        """X (Twitter) video post. access_token = OAuth2 user token with
        media.write + tweet.write. Chunked media upload then create post."""
        size = video.stat().st_size
        headers = {"Authorization": f"Bearer {acct.access_token}"}
        async with httpx.AsyncClient(timeout=600) as client:
            init = await client.post(
                "https://api.x.com/2/media/upload",
                headers=headers,
                data={"command": "INIT", "total_bytes": str(size),
                      "media_type": "video/mp4", "media_category": "tweet_video"})
            init.raise_for_status()
            media_id = init.json()["data"]["id"]
            data = video.read_bytes()
            chunk = 4 * 1024 * 1024
            for i in range(0, len(data), chunk):
                seg = await client.post(
                    "https://api.x.com/2/media/upload",
                    headers=headers,
                    data={"command": "APPEND", "media_id": media_id,
                          "segment_index": str(i // chunk)},
                    files={"media": ("clip.mp4", data[i:i+chunk], "video/mp4")})
                seg.raise_for_status()
            fin = await client.post(
                "https://api.x.com/2/media/upload",
                headers=headers,
                data={"command": "FINALIZE", "media_id": media_id})
            fin.raise_for_status()
            # wait for processing if needed
            info = (fin.json().get("data") or {}).get("processing_info") or {}
            import asyncio as _a
            while info.get("state") in ("pending", "in_progress"):
                await _a.sleep(info.get("check_after_secs", 5))
                st = await client.get(
                    "https://api.x.com/2/media/upload",
                    headers=headers,
                    params={"command": "STATUS", "media_id": media_id})
                st.raise_for_status()
                info = (st.json().get("data") or {}).get("processing_info") or {}
            if info.get("state") == "failed":
                raise RuntimeError(f"X media processing failed: {info}")
            post = await client.post(
                "https://api.x.com/2/tweets",
                headers={**headers, "Content-Type": "application/json"},
                json={"text": caption[:280],
                      "media": {"media_ids": [str(media_id)]}})
            post.raise_for_status()
            tid = (post.json().get("data") or {}).get("id")
        return {"external_post_id": tid,
                "external_url": f"https://x.com/i/status/{tid}" if tid else None}

    async def _host_video_public(self, video: Path) -> Optional[str]:
        """Upload to S3 when configured; return HTTPS URL."""
        bucket = getattr(settings, "AWS_S3_OUTPUT_BUCKET", None)
        if not bucket:
            meta_base = None
            return None
        try:
            import boto3

            key = f"{getattr(settings, 'AWS_S3_OUTPUT_PREFIX', 'fookin-clipped-outputs/').rstrip('/')}/publish/{video.name}"
            kwargs = {"region_name": settings.AWS_REGION or "us-east-1"}
            if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
                kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
                kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
            s3 = boto3.client("s3", **kwargs)
            extra = {"ContentType": "video/mp4", "ACL": "public-read"}
            try:
                s3.upload_file(str(video), bucket, key, ExtraArgs=extra)
            except Exception:
                # bucket may block ACLs — try without
                s3.upload_file(
                    str(video), bucket, key, ExtraArgs={"ContentType": "video/mp4"}
                )
            region = settings.AWS_REGION or "us-east-1"
            if region == "us-east-1":
                return f"https://{bucket}.s3.amazonaws.com/{key}"
            return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"
        except Exception as e:
            logger.warning(f"S3 host failed: {e}")
            return None


publishing_service = PublishingService()
