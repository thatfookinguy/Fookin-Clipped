"""
Fookin Clipped AI Video Generation Foundation
Pluggable provider layer for high-quality AI video.
Default: disabled (Nova Reel EOL 2026-09-30).
Supported: local placeholder; runway/kling/luma scaffolds; legacy nova (unsupported).
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Dict, Any, List
from loguru import logger
from config.settings import settings


class AIVideoProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def is_available(self) -> bool:
        ...

    @abstractmethod
    async def generate_clip(
        self,
        prompt: str,
        duration: float = 5.0,
        resolution: str = "1280x768",
        output_path: Path = None,
        seed: Optional[int] = None,
    ) -> Path:
        """Generate a single video clip from a text prompt."""
        ...

    async def generate_scene_clip(self, scene_visual: str, duration: float,
                                  output_path: Path, enhance: bool = True,
                                  quality: str = None, orientation: str = None) -> Path:
        # Fookin HD: enhancer always on, house resolution by default
        from services import house_style
        prompt = scene_visual
        if enhance:
            from services import prompt_enhancer as pe
            if pe.enabled():
                provider = self.name if self.name in pe.PROVIDERS else "generic"
                prompt = pe.enhance_sync(scene_visual, kind="video",
                                         style="fookin_hd", provider=provider)
        params = house_style.provider_params(self.name, quality, orientation)
        logger.info(f"Fookin HD {self.name}: {params}")
        return await self.generate_clip(prompt, duration=duration,
                                        resolution=params["resolution"],
                                        output_path=output_path)


class NullProvider(AIVideoProvider):
    """Default: no AI video. Falls back to solid-color / text slides."""
    name = "none"

    async def is_available(self) -> bool:
        return True

    async def generate_clip(self, prompt, duration=5.0, resolution="1280x768", output_path=None, seed=None):
        raise NotImplementedError("AI video provider not configured (AI_VIDEO_PROVIDER=none)")


class LocalPlaceholderProvider(AIVideoProvider):
    """
    Local placeholder that creates a short animated gradient clip via FFmpeg.
    Useful for end-to-end testing without paid APIs.
    """
    name = "local"

    async def is_available(self) -> bool:
        return True

    async def generate_clip(
        self,
        prompt: str,
        duration: float = 5.0,
        resolution: str = "1280x768",
        output_path: Path = None,
        seed: Optional[int] = None,
    ) -> Path:
        from services.ffmpeg_service import ffmpeg_service
        import hashlib

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        w, h = map(int, resolution.split("x"))

        # Deterministic color from prompt
        hsh = hashlib.md5(prompt.encode()).hexdigest()
        color1 = f"0x{hsh[:6]}"
        color2 = f"0x{hsh[6:12]}"

        # Simple gradient animation
        cmd = [
            ffmpeg_service.ffmpeg, "-y",
            "-f", "lavfi",
            "-i", f"gradients=s={w}x{h}:c0={color1}:c1={color2}:x0=0:y0=0:x1={w}:y1={h}:duration={duration}:speed=0.1",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-maxrate", "12M", "-bufsize", "24M",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-t", str(duration),
            str(output_path),
        ]
        await ffmpeg_service._run(cmd)
        logger.info(f"Local AI-video placeholder created: {output_path.name}")
        return output_path


class MuAPIProvider(AIVideoProvider):
    """Real AI video via MuAPI (Kling/Veo/Sora catalog, one key)."""
    name = "muapi"

    async def is_available(self) -> bool:
        from services import muapi_service
        return muapi_service.configured()

    async def generate_clip(self, prompt, duration=5.0, resolution="1080x1920",
                            output_path=None, seed=None):
        from services import muapi_service
        return await muapi_service.generate_video(
            prompt, Path(output_path), duration=duration,
            resolution=resolution)


class RunwayProvider(AIVideoProvider):
    """Foundation for Runway Gen-3 / Gen-4 API (requires API key)."""
    name = "runway"

    def __init__(self):
        self.api_key = settings.AI_VIDEO_API_KEY
        self.base_url = settings.AI_VIDEO_BASE_URL or "https://api.dev.runwayml.com/v1"

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def generate_clip(self, prompt, duration=5.0, resolution="1280x768", output_path=None, seed=None):
        # Placeholder – implement with actual Runway API when key is present
        raise NotImplementedError(
            "Runway provider scaffold ready. Set AI_VIDEO_API_KEY and implement the HTTP calls."
        )


class KlingProvider(AIVideoProvider):
    name = "kling"

    async def is_available(self) -> bool:
        return bool(settings.AI_VIDEO_API_KEY)

    async def generate_clip(self, prompt, duration=5.0, resolution="1280x768", output_path=None, seed=None):
        raise NotImplementedError("Kling provider scaffold ready.")


class LumaProvider(AIVideoProvider):
    name = "luma"

    async def is_available(self) -> bool:
        return bool(settings.AI_VIDEO_API_KEY)

    async def generate_clip(self, prompt, duration=5.0, resolution="1280x768", output_path=None, seed=None):
        raise NotImplementedError("Luma Dream Machine provider scaffold ready.")



class NovaReelProvider(AIVideoProvider):
    """
    Amazon Bedrock Nova Reel – TEXT_TO_VIDEO via StartAsyncInvoke.
    Output is written to S3; we poll GetAsyncInvoke then download the MP4.
    """
    name = "nova"

    def __init__(self):
        self.model_id = settings.NOVA_MODEL_ID
        self.region = settings.AWS_REGION or "us-east-1"
        self.bucket = settings.NOVA_S3_OUTPUT_BUCKET or settings.AWS_S3_OUTPUT_BUCKET
        # Nova Reel: end of support 2026-09-30 — retained for legacy only
        self.prefix = (settings.NOVA_S3_OUTPUT_PREFIX or "nova-outputs/").lstrip("/")
        if self.prefix and not self.prefix.endswith("/"):
            self.prefix += "/"
        self.duration = int(settings.NOVA_DURATION_SECONDS or 6)
        self.fps = int(settings.NOVA_FPS or 24)
        self.dimension = settings.NOVA_DIMENSION or "1280x720"
        self.poll_interval = float(settings.NOVA_POLL_INTERVAL or 10.0)
        self.poll_timeout = int(settings.NOVA_POLL_TIMEOUT or 600)

    def _session_kwargs(self) -> dict:
        kwargs = {"region_name": self.region}
        if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
            kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
            kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
        return kwargs

    def _bedrock(self):
        import boto3
        return boto3.client("bedrock-runtime", **self._session_kwargs())

    def _s3(self):
        import boto3
        return boto3.client("s3", **self._session_kwargs())

    async def is_available(self) -> bool:
        if not self.bucket:
            return False
        try:
            import boto3  # noqa: F401
            return True
        except Exception:
            return False

    async def generate_clip(
        self,
        prompt: str,
        duration: float = 6.0,
        resolution: str = "1280x720",
        output_path: Path = None,
        seed: Optional[int] = None,
        image_path: Optional[Path] = None,
    ) -> Path:
        import asyncio
        import json
        import tempfile
        from datetime import datetime

        if not self.bucket:
            raise RuntimeError("NOVA_S3_OUTPUT_BUCKET is required for Nova Reel")

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Nova works in 6-second increments
        dur = self.duration
        try:
            if duration and int(duration) >= 6:
                dur = 6 * max(1, int(round(duration / 6.0)))
        except Exception:
            dur = self.duration

        dimension = resolution if "x" in str(resolution) else self.dimension
        # Map common job resolutions to Nova-friendly sizes
        if dimension in ("1920x1080", "1280x720"):
            pass
        elif dimension in ("1080x1920",):
            dimension = "720x1280"
        elif dimension in ("1080x1080",):
            dimension = "1280x720"

        # Aspect from dimension
        try:
            w, h = map(int, dimension.split("x"))
            if w == h:
                aspect = "1:1"
            elif h > w:
                aspect = "9:16"
            else:
                aspect = "16:9"
        except Exception:
            aspect = "16:9"

        text_params: Dict[str, Any] = {"text": prompt[:4000]}
        # Optional image-to-video when a scene still exists
        if image_path and Path(image_path).exists():
            import base64
            b64 = base64.b64encode(Path(image_path).read_bytes()).decode("ascii")
            text_params["images"] = [
                {
                    "format": "png" if str(image_path).lower().endswith(".png") else "jpeg",
                    "source": {"bytes": b64},
                }
            ]

        model_input = {
            "taskType": "TEXT_TO_VIDEO",
            "textToVideoParams": text_params,
            "videoGenerationConfig": {
                "durationSeconds": dur,
                "fps": self.fps,
                "dimension": dimension,
                "aspectRatio": aspect,
            },
        }

        s3_uri = f"s3://{self.bucket}/{self.prefix}"
        command_input = {
            "modelId": self.model_id,
            "contentType": "application/json",
            "accept": "application/json",
            "modelInput": model_input,
            "outputDataConfig": {
                "s3OutputDataConfig": {"s3Uri": s3_uri},
            },
        }

        logger.info(f"Nova Reel start: model={self.model_id} duration={dur}s → {s3_uri}")

        def _start():
            client = self._bedrock()
            # bedrock-runtime StartAsyncInvoke expects modelInput as a string or dict depending on SDK
            # Use the low-level shape: modelInput as dict is supported in recent boto3
            return client.start_async_invoke(**command_input)

        loop = asyncio.get_event_loop()
        try:
            start_resp = await loop.run_in_executor(None, _start)
        except TypeError:
            # Older SDK may want modelInput serialized
            def _start_json():
                client = self._bedrock()
                ci = dict(command_input)
                ci["modelInput"] = json.dumps(model_input)
                return client.start_async_invoke(**ci)
            start_resp = await loop.run_in_executor(None, _start_json)
        except Exception as e:
            # Fallback: some regions use bedrock client + invoke with different API
            logger.error(f"Nova StartAsyncInvoke failed: {e}")
            raise

        invocation_arn = start_resp.get("invocationArn") or start_resp.get("InvocationArn")
        if not invocation_arn:
            raise RuntimeError(f"Nova Reel did not return invocationArn: {start_resp}")
        logger.info(f"Nova Reel queued: {invocation_arn}")

        # Poll until complete
        deadline = asyncio.get_event_loop().time() + self.poll_timeout
        status = "InProgress"
        final = None
        while asyncio.get_event_loop().time() < deadline:
            def _status():
                return self._bedrock().get_async_invoke(invocationArn=invocation_arn)
            resp = await loop.run_in_executor(None, _status)
            status = resp.get("status") or resp.get("Status") or "Unknown"
            logger.debug(f"Nova status: {status}")
            if status == "Completed":
                final = resp
                break
            if status == "Failed":
                failure = resp.get("failureMessage") or resp.get("FailureMessage") or resp
                raise RuntimeError(f"Nova Reel job failed: {failure}")
            await asyncio.sleep(self.poll_interval)
        else:
            raise RuntimeError(f"Nova Reel timed out after {self.poll_timeout}s (arn={invocation_arn})")

        # Resolve S3 output and download first video object
        out_cfg = (
            final.get("outputDataConfig")
            or final.get("OutputDataConfig")
            or {}
        )
        s3_out = (
            out_cfg.get("s3OutputDataConfig")
            or out_cfg.get("S3OutputDataConfig")
            or {}
        )
        out_uri = s3_out.get("s3Uri") or s3_out.get("S3Uri") or s3_uri
        logger.info(f"Nova completed → {out_uri}")

        video_bytes = await loop.run_in_executor(
            None, lambda: self._download_s3_video(out_uri, invocation_arn)
        )
        output_path.write_bytes(video_bytes)
        logger.info(f"Nova Reel saved: {output_path} ({len(video_bytes)} bytes)")
        return output_path

    def _download_s3_video(self, s3_uri: str, invocation_arn: str) -> bytes:
        """List prefix and download the newest .mp4 (or sole media object)."""
        if not s3_uri.startswith("s3://"):
            raise RuntimeError(f"Unexpected S3 URI: {s3_uri}")
        rest = s3_uri[5:]
        bucket, _, prefix = rest.partition("/")
        # Invocation-specific subprefix often includes the arn id
        arn_tail = invocation_arn.split("/")[-1] if invocation_arn else ""
        s3 = self._s3()

        candidates = []
        paginator = s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents") or []:
                key = obj["Key"]
                if key.lower().endswith((".mp4", ".mov", ".webm")):
                    candidates.append((obj.get("LastModified"), key))
                elif arn_tail and arn_tail in key and obj.get("Size", 0) > 1000:
                    candidates.append((obj.get("LastModified"), key))

        if not candidates:
            # Broader search under configured prefix
            for page in paginator.paginate(Bucket=bucket, Prefix=self.prefix):
                for obj in page.get("Contents") or []:
                    key = obj["Key"]
                    if key.lower().endswith(".mp4"):
                        candidates.append((obj.get("LastModified"), key))

        if not candidates:
            raise RuntimeError(f"No video object found under {s3_uri}")

        candidates.sort(key=lambda x: x[0] or 0, reverse=True)
        key = candidates[0][1]
        logger.info(f"Downloading s3://{bucket}/{key}")
        obj = s3.get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()

    async def generate_scene_clip(
        self,
        scene_visual: str,
        duration: float,
        output_path: Path,
        image_path: Optional[Path] = None,
        enhance: bool = True,
    ) -> Path:
        prompt = scene_visual
        if enhance:
            from services import prompt_enhancer as pe
            if pe.enabled():
                prompt = pe.enhance_sync(scene_visual, kind="video",
                                         style="fookin_hd")
        return await self.generate_clip(
            prompt,
            duration=duration,
            resolution=self.dimension,
            output_path=output_path,
            image_path=image_path,
        )



def get_ai_video_provider() -> AIVideoProvider:
    provider = (settings.AI_VIDEO_PROVIDER or "none").lower()
    mapping = {
        "none": NullProvider,
        "disabled": NullProvider,
        "local": LocalPlaceholderProvider,
        "muapi": MuAPIProvider,
        "runway": RunwayProvider,
        "kling": KlingProvider,
        "luma": LumaProvider,
    }
    cls = mapping.get(provider, NullProvider)
    instance = cls()
    logger.info(f"AI Video provider: {instance.name}")
    return instance


ai_video_provider = get_ai_video_provider()
