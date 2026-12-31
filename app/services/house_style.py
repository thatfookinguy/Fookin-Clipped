"""Fookin HD — house style engraved as the default.

Chris's rule: HD videos his way every time, without writing prompts.
Every AI video/image generation and every export defaults to this preset:
prompt enhancer always on with the house camera/lens/light/texture stack,
1080x1920 vertical (1920x1080 landscape option), 30fps, CRF 18 encode,
-14 LUFS audio. "Fast" is the only opt-down.

Honest limits: true HD detail depends on the provider/source. We request
the highest resolution each provider offers and upscale+sharpen low-res
sources with lanczos+unsharp, but upscaling cannot invent native detail.
"""
from __future__ import annotations
from typing import Any, Dict, Optional
from config.settings import settings

QUALITIES = ("hd", "fast")
ORIENTATIONS = ("vertical", "landscape", "square")

_PROFILES = {
    "hd": dict(crf=18, preset="medium", maxrate="12M", bufsize="24M",
               audio_bitrate="192k", fps=30, sharpen=True),
    "fast": dict(crf=23, preset="veryfast", maxrate="6M", bufsize="12M",
                 audio_bitrate="96k", fps=30, sharpen=False),
}
_SIZES = {"vertical": (1080, 1920), "landscape": (1920, 1080),
          "square": (1080, 1080)}
_FAST_SIZES = {"vertical": (720, 1280), "landscape": (1280, 720),
               "square": (720, 720)}

HOUSE_STACK = {
    "camera": "vertical 9:16, shot on ARRI Alexa 65, subject fills the frame, eye-level",
    "lens": "85mm prime lens, shallow depth of field, creamy background bokeh",
    "lighting": "golden-hour key light with soft rim light, catchlight in the eyes, practical lights glowing in frame",
    "motion": "slow dolly-in, one continuous take, smooth 30fps motion, subject stays centered",
    "texture": "fine film grain, natural skin texture with visible pores and slight sheen, fabric weave detail, unretouched",
    "composition": "subject centered with headroom for captions, clean background separation, nothing cropped at the edges",
    "detail": "visible skin pores, flyaway hairs, one small unglamorous detail, imperfect and real",
    "grade": "rich contrast, deep blacks, true skin tones, purple-leaning shadows",
}

def default_quality() -> str:
    q = str(getattr(settings, "HOUSE_QUALITY", "hd") or "hd").lower()
    return q if q in QUALITIES else "hd"

def default_orientation() -> str:
    o = str(getattr(settings, "HOUSE_ORIENTATION", "vertical") or "vertical").lower()
    return o if o in ORIENTATIONS else "vertical"

def resolve(quality: Optional[str] = None,
            orientation: Optional[str] = None) -> Dict[str, Any]:
    q = (quality or default_quality()).lower()
    q = q if q in QUALITIES else "hd"
    o = (orientation or default_orientation()).lower()
    o = o if o in ORIENTATIONS else "vertical"
    w, h = (_SIZES if q == "hd" else _FAST_SIZES)[o]
    return {"quality": q, "orientation": o, "width": w, "height": h,
            "resolution": f"{w}x{h}", "aspect": "9:16" if o == "vertical"
            else "16:9" if o == "landscape" else "1:1",
            **_PROFILES[q]}

def provider_params(provider: str, quality: Optional[str] = None,
                    orientation: Optional[str] = None) -> Dict[str, Any]:
    """Request the highest resolution each provider offers."""
    p = resolve(quality, orientation)
    hd = p["quality"] == "hd"
    base = {"resolution": p["resolution"], "width": p["width"],
            "height": p["height"], "aspect_ratio": p["aspect"],
            "fps": p["fps"]}
    extra = {
        "runway": {"ratio": p["resolution"] if hd else "720:1280"},
        "kling": {"mode": "pro" if hd else "std", "aspect_ratio": p["aspect"]},
        "luma": {"aspect_ratio": p["aspect"]},
        "veo": {"resolution": "1080p" if hd else "720p",
                "aspectRatio": p["aspect"]},
        "sora": {"size": p["resolution"]},
        "openai": {"size": "1024x1792" if p["orientation"] == "vertical"
                   else "1792x1024" if p["orientation"] == "landscape"
                   else "1024x1024",
                   "quality": "hd" if hd else "standard"},
        "stability": {"aspect_ratio": p["aspect"], "output_format": "png"},
        "replicate": {"width": p["width"], "height": p["height"],
                      "aspect_ratio": p["aspect"]},
        "muapi": {"aspect_ratio": p["aspect"],
                  "resolution_label": "1080p" if hd else "720p"},
    }
    return {**base, **extra.get((provider or "").lower(), {})}

def scale_filter(width: int, height: int, quality: Optional[str] = None,
                 crop_x: str = "(iw-ow)/2") -> str:
    """Lanczos scale+crop; mild unsharp on HD so upscaled sources hold up."""
    p = resolve(quality)
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase:"
          f"flags=lanczos,crop={width}:{height}:{crop_x}:0,setsar=1,"
          f"fps={p['fps']}")
    if p["sharpen"]:
        vf += ",unsharp=5:5:0.6:5:5:0.0"
    return vf + ",format=yuv420p"

def encode_args(quality: Optional[str] = None) -> list:
    p = resolve(quality)
    return ["-c:v", "libx264", "-profile:v", "high", "-level", "4.2",
            "-preset", p["preset"], "-crf", str(p["crf"]),
            "-maxrate", p["maxrate"], "-bufsize", p["bufsize"],
            "-pix_fmt", "yuv420p",
            "-x264-params", "aq-mode=3:ref=4:bframes=3:me=hex:subme=6"]

def public() -> Dict[str, Any]:
    return {"name": "Fookin HD", "default_quality": default_quality(),
            "default_orientation": default_orientation(),
            "stack": HOUSE_STACK, "profiles": {k: resolve(k) for k in QUALITIES},
            "note": "Enhancer always on. True HD depends on provider/source; "
                    "upscaling sharpens but cannot invent native detail."}
