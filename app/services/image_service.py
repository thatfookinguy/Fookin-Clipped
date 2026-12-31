"""
Fookin Clipped Image Generation Service
Providers: OpenAI DALL-E, Stability, Replicate, local placeholder.
Generates one still image per scene for Ken Burns / slideshow assembly.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
import base64
import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings


class ImageProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def is_available(self) -> bool:
        ...

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        output_path: Path,
        size: Optional[str] = None,
        style: Optional[str] = None,
    ) -> Path:
        ...


class OpenAIImageProvider(ImageProvider):
    name = "openai"

    def __init__(self):
        self.api_key = settings.IMAGE_API_KEY
        self.base_url = (settings.IMAGE_BASE_URL or "https://api.openai.com/v1").rstrip("/")
        self.model = settings.IMAGE_MODEL or "dall-e-3"

    async def is_available(self) -> bool:
        return bool(self.api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=15))
    async def generate(
        self,
        prompt: str,
        output_path: Path,
        size: Optional[str] = None,
        style: Optional[str] = None,
    ) -> Path:
        if not self.api_key:
            raise RuntimeError("IMAGE_API_KEY not set for OpenAI image generation")

        size = size or settings.IMAGE_SIZE or "1024x1792"
        # DALL-E 3 allowed sizes
        if size not in ("1024x1024", "1792x1024", "1024x1792"):
            size = "1024x1792"

        full_prompt = prompt
        if style:
            full_prompt = f"{prompt}. Style: {style}"

        payload = {
            "model": self.model,
            "prompt": full_prompt[:4000],
            "n": 1,
            "size": size,
            "response_format": "b64_json",
            "quality": "hd",  # Fookin HD: highest available
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self.base_url}/images/generations",
                json=payload,
                headers=headers,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"OpenAI image error {resp.status_code}: {resp.text[:500]}")
            data = resp.json()
            b64 = data["data"][0]["b64_json"]

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(base64.b64decode(b64))
        logger.info(f"OpenAI image saved: {output_path.name}")
        return output_path


class StabilityImageProvider(ImageProvider):
    name = "stability"

    def __init__(self):
        self.api_key = settings.IMAGE_API_KEY
        self.base_url = (
            settings.IMAGE_BASE_URL or "https://api.stability.ai/v2beta/stable-image/generate"
        ).rstrip("/")

    async def is_available(self) -> bool:
        return bool(self.api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=15))
    async def generate(
        self,
        prompt: str,
        output_path: Path,
        size: Optional[str] = None,
        style: Optional[str] = None,
    ) -> Path:
        if not self.api_key:
            raise RuntimeError("IMAGE_API_KEY not set for Stability")

        full_prompt = f"{prompt}. Style: {style}" if style else prompt
        # core SD3 endpoint
        url = f"{self.base_url}/sd3"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "image/*",
        }
        from services import house_style
        data = {
            "prompt": full_prompt[:2000],
            "output_format": "png",
            "aspect_ratio": house_style.resolve()["aspect"],
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, headers=headers, data=data)
            if resp.status_code >= 400:
                raise RuntimeError(f"Stability error {resp.status_code}: {resp.text[:500]}")
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(resp.content)
        logger.info(f"Stability image saved: {output_path.name}")
        return output_path


def _replicate_hd():
    from services import house_style
    pp = house_style.provider_params("replicate")
    return {k: pp[k] for k in ("width", "height", "aspect_ratio")}


class ReplicateImageProvider(ImageProvider):
    name = "replicate"

    def __init__(self):
        self.api_key = settings.IMAGE_API_KEY
        self.model = settings.IMAGE_MODEL or "black-forest-labs/flux-schnell"

    async def is_available(self) -> bool:
        return bool(self.api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=20))
    async def generate(
        self,
        prompt: str,
        output_path: Path,
        size: Optional[str] = None,
        style: Optional[str] = None,
    ) -> Path:
        if not self.api_key:
            raise RuntimeError("IMAGE_API_KEY not set for Replicate")

        full_prompt = f"{prompt}. Style: {style}" if style else prompt
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Prefer": "wait",
        }
        payload = {
            "input": {"prompt": full_prompt, **_replicate_hd()},
        }

        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                f"https://api.replicate.com/v1/models/{self.model}/predictions",
                headers=headers,
                json=payload,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Replicate error {resp.status_code}: {resp.text[:500]}")
            data = resp.json()
            # Prefer wait returns completed prediction with output URL(s)
            output = data.get("output")
            if isinstance(output, list):
                url = output[0]
            elif isinstance(output, str):
                url = output
            else:
                raise RuntimeError(f"Unexpected Replicate output: {data}")

            img = await client.get(url)
            img.raise_for_status()
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(img.content)

        logger.info(f"Replicate image saved: {output_path.name}")
        return output_path


class MuAPIImageProvider(ImageProvider):
    name = "muapi"

    async def is_available(self) -> bool:
        from services import muapi_service
        return muapi_service.configured()

    async def generate(self, prompt, output_path, size=None, style=None):
        from services import muapi_service
        full = f"{prompt}. Style: {style}" if style else prompt
        return await muapi_service.generate_image(full, Path(output_path),
                                                  size=size)


class LocalPlaceholderImageProvider(ImageProvider):
    """Pillow gradient card when no API key – keeps pipeline runnable."""
    name = "local"

    async def is_available(self) -> bool:
        return True

    async def generate(
        self,
        prompt: str,
        output_path: Path,
        size: Optional[str] = None,
        style: Optional[str] = None,
    ) -> Path:
        from PIL import Image, ImageDraw, ImageFont
        import hashlib

        size = size or settings.IMAGE_SIZE or "1920x1080"
        w, h = map(int, size.lower().split("x"))
        hsh = hashlib.md5(prompt.encode()).hexdigest()
        c1 = tuple(int(hsh[i : i + 2], 16) for i in (0, 2, 4))
        c2 = tuple(int(hsh[i : i + 2], 16) for i in (6, 8, 10))

        img = Image.new("RGB", (w, h), c1)
        draw = ImageDraw.Draw(img)
        for y in range(h):
            ratio = y / max(h - 1, 1)
            r = int(c1[0] * (1 - ratio) + c2[0] * ratio)
            g = int(c1[1] * (1 - ratio) + c2[1] * ratio)
            b = int(c1[2] * (1 - ratio) + c2[2] * ratio)
            draw.line([(0, y), (w, y)], fill=(r, g, b))

        label = (prompt[:80] + "…") if len(prompt) > 80 else prompt
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        draw.rectangle([40, h // 2 - 40, w - 40, h // 2 + 40], fill=(0, 0, 0, 128))
        draw.text((60, h // 2 - 10), label, fill=(255, 255, 255), font=font)

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path, "PNG")
        logger.info(f"Local placeholder image: {output_path.name}")
        return output_path


class NullImageProvider(ImageProvider):
    name = "none"

    async def is_available(self) -> bool:
        return False

    async def generate(self, prompt, output_path, size=None, style=None):
        raise RuntimeError("Image generation disabled (IMAGE_PROVIDER=none)")


def get_image_provider() -> ImageProvider:
    name = (settings.IMAGE_PROVIDER or "none").lower()
    mapping = {
        "openai": OpenAIImageProvider,
        "stability": StabilityImageProvider,
        "replicate": ReplicateImageProvider,
        "muapi": MuAPIImageProvider,
        "local": LocalPlaceholderImageProvider,
        "none": NullImageProvider,
    }
    cls = mapping.get(name, NullImageProvider)
    provider = cls()
    logger.info(f"Image provider: {provider.name}")
    return provider


class ImageService:
    def __init__(self):
        self.provider = get_image_provider()

    async def is_available(self) -> bool:
        return await self.provider.is_available()

    async def generate_scene_image(
        self,
        visual_description: str,
        output_path: Path,
        style: Optional[str] = None,
        enhance: bool = True,
        quality: str = None,
        orientation: str = None,
    ) -> Path:
        from services import house_style
        prompt = visual_description
        if enhance:
            from services import prompt_enhancer as pe
            if pe.enabled():
                prompt = pe.enhance_sync(visual_description, kind="image",
                                         style="fookin_hd")
        params = house_style.provider_params(self.provider.name, quality, orientation)
        logger.info(f"Fookin HD image {self.provider.name}: {params}")
        return await self.provider.generate(
            prompt=prompt,
            output_path=output_path,
            size=params.get("size") or params["resolution"],
            style=style,
        )


image_service = ImageService()
