"""Prompt Enhancer — plain idea -> pro generation prompt.

Why: "realistic" alone is a weak instruction for video/image models. They
respond to camera/photography language: shot type, lens, depth of field,
lighting, motion, texture, composition, plus explicit negatives (morphing,
extra fingers, text, logos). This service rewrites a plain idea with that
stack, tuned per kind (video/image/coloring), style, and provider.

Path: OpenRouter rewrite when OPENROUTER_API_KEY is set (structured JSON,
validated, falls back on any error); otherwise a deterministic template
stack so it works with no keys at all.

Wiring: image_service.generate_scene_image and
ai_video_foundation.AIVideoProvider.generate_scene_clip enhance before the
provider call unless disabled (settings.PROMPT_ENHANCER_ENABLED=false or
per-call enhance=False). Coloring pages already carry their own line-art
stack, so they are not double-enhanced.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from loguru import logger

from config.settings import settings

KINDS = ("video", "image", "coloring")
STYLES = ("fookin_hd", "cinematic", "ugc", "product", "anime", "realistic")
PROVIDERS = ("generic", "runway", "kling", "luma", "veo", "sora")

# ── Style stacks: the vocabulary models actually respond to ─────────────
_STYLE: Dict[str, Dict[str, str]] = {
    "fookin_hd": {
        "camera": "vertical 9:16, shot on ARRI Alexa 65, subject fills the frame, eye-level",
        "lens": "85mm prime lens, shallow depth of field, creamy background bokeh",
        "lighting": "golden-hour key light with soft rim light, catchlight in the eyes, practical lights glowing in frame",
        "motion": "slow dolly-in, one continuous take, smooth 30fps motion, subject stays centered",
        "texture": "fine film grain, natural skin texture with visible pores and slight sheen, fabric weave detail, unretouched",
        "composition": "subject centered with headroom for captions, clean background separation, nothing cropped at the edges",
        "detail": "visible skin pores, flyaway hairs, one small unglamorous detail, imperfect and real",
        "grade": "rich contrast, deep blacks, true skin tones, purple-leaning shadows",
    },
    "cinematic": {
        "camera": "shot on ARRI Alexa 65, anamorphic widescreen framing",
        "lens": "85mm prime lens, shallow depth of field, creamy background bokeh",
        "lighting": "golden-hour key light with soft rim light, volumetric haze, "
                    "practical lights glowing in frame",
        "motion": "slow dolly-in, one continuous take, 24fps motion blur",
        "texture": "fine 35mm film grain, natural skin texture with visible pores, "
                   "fabric weave detail, unretouched",
        "composition": "rule-of-thirds composition, subject on the left third, "
                       "leading lines toward the subject, generous headroom",
        "detail": "visible skin pores and slight sheen, catchlight in the eyes from the key light, one small unglamorous detail (loose thread, dust in the light, scuffed surface), imperfect and unretouched",
        "grade": "teal-and-amber color grade, rich contrast, deep blacks",
    },
    "ugc": {
        "camera": "shot on a flagship smartphone front camera, vertical 9:16, "
                  "arm's-length selfie framing",
        "lens": "24mm wide lens, deep focus, everything sharp front to back",
        "lighting": "bright soft window light from the side, natural daylight, "
                    "no studio setup look",
        "motion": "natural handheld micro-shake, slight reframing as the subject "
                  "talks and gestures, one unbroken take",
        "texture": "real skin texture, minor imperfections kept, everyday clothing "
                   "fabric detail, no beauty filter",
        "composition": "subject centered chest-up, eye-level angle, real lived-in "
                       "background slightly out of focus",
        "detail": "natural skin with pores and minor blemishes kept, catchlight from the window in the eyes, flyaway hairs, one everyday imperfection in frame, no beauty filter",
        "grade": "true-to-life phone color, slightly warm white balance",
    },
    "product": {
        "camera": "studio product photography on a locked-off tripod, hero angle "
                  "slightly above eye level",
        "lens": "100mm macro lens, tack-sharp focus on the product, gentle "
                "background falloff",
        "lighting": "large softbox key light, clean rim light tracing the edges, "
                    "soft shadow beneath, subtle reflection on the surface",
        "motion": "slow 360-degree turntable rotation, perfectly smooth, "
                  "no camera shake",
        "texture": "crisp material detail — brushed metal, matte finish, printed "
                   "label edges sharp and legible-free of invented text",
        "composition": "product centered with negative space around it, "
                       "clean seamless backdrop, premium e-commerce framing",
        "detail": "one honest material detail (fine scratches, stitching, condensation, brushed grain), contact shadow where it meets the surface, no invented label text",
        "grade": "clean neutral color, true product colors, bright and airy",
    },
    "anime": {
        "camera": "hand-drawn anime keyframe, cinematic anime film framing",
        "lens": "flat 2D perspective with painted depth, layered parallax background",
        "lighting": "cel-shaded lighting, soft gradient sky, glowing rim light on "
                    "hair and shoulders, sparkle highlights",
        "motion": "smooth 2D animation on twos, flowing hair and clothing, "
                  "gentle camera pan across the scene",
        "texture": "clean line art, flat color fills with soft airbrush shading, "
                   "painterly background detail",
        "composition": "dynamic diagonal composition, expressive character pose, "
                       "detailed environment framing the subject",
        "detail": "expressive eyes with a named highlight shape, one small background detail that tells the story, consistent character design",
        "grade": "vibrant saturated anime palette, warm sunset tones",
    },
    "realistic": {
        "camera": "full-frame mirrorless camera, documentary photography framing",
        "lens": "50mm lens at f/2.8, natural perspective, moderate depth of field",
        "lighting": "available natural light, soft shadows, realistic falloff, "
                    "no artificial glow",
        "motion": "steady observational camera, subtle natural movement, "
                  "real-time motion, no slow motion",
        "texture": "photoreal skin with pores and fine lines, individual hair "
                   "strands, true material surfaces, sensor-level detail",
        "composition": "candid framing, subject off-center, believable everyday "
                       "environment, nothing staged-looking",
        "detail": "skin pores, uneven tone and fine lines kept, visible limbal ring and catchlight from the named light source, one small lived-in detail, nothing airbrushed",
        "grade": "neutral true color, accurate white balance, no filter look",
    },
}

# Kind adjustments: stills have no motion; coloring is line art, not photo.
_COLORING = {
    "camera": "flat straight-on view, full scene inside the page borders",
    "lens": "no perspective distortion, even scale across the page",
    "lighting": "no shading at all, pure white background",
    "motion": "static scene, frozen friendly moment",
    "texture": "bold clean black outlines, large open areas to color, "
               "no gray, no gradients, no cross-hatching",
    "composition": "centered main subject with simple background elements, "
                   "clear separation between shapes",
    "detail": "one simple friendly background detail, large open shapes",
    "grade": "black and white line art only",
}

_PROVIDER_NOTES = {
    "generic": "Works in most generators; paste the negative prompt into the "
               "negative field if the tool has one.",
    "runway": "Runway responds well to explicit camera-movement verbs first; "
              "keep one camera move per clip.",
    "kling": "Kling likes a clear subject + one action + camera move; avoid "
             "stacking multiple actions in one prompt.",
    "luma": "Luma Dream Machine: lead with the subject and motion; use keyframes "
            "for start/end control on longer moves.",
    "veo": "Veo can add native audio — describe ambient sound/dialogue in the "
           "prompt if you want it; negatives go in the prompt as 'no ...' phrasing.",
    "sora": "Sora rewards shot-list detail and physics cues (weight, momentum, "
            "contact shadows); describe the full shot in order.",
}

_PROVIDER_TWEAK = {
    "runway": "camera movement: slow dolly in, subject stays in frame",
    "kling": "smooth natural motion, stable subject identity throughout",
    "luma": "seamless continuous motion, consistent character design",
    "veo": "natural ambient sound, no background music",
    "sora": "physically plausible motion, consistent lighting and shadows "
            "throughout the shot",
}

_NEGATIVE = {
    "video": "morphing, warping face, changing identity, extra fingers, extra "
             "limbs, deformed hands, flickering, jitter, text, subtitles, "
             "watermark, logo, brand logos, low quality, blurry, cartoonish "
             "unless requested",
    "image": "extra fingers, deformed hands, distorted face, duplicate subject, "
             "text, watermark, logo, brand logos, blurry, low resolution, "
             "oversaturated, plastic skin",
    "coloring": "shading, gray tones, gradients, color, text, words, letters, "
                "watermark, brand logos, trademarks, branded clothing or shoes, "
                "photorealistic, messy lines, cropped subject",
}


def _clean_idea(idea: str) -> str:
    idea = re.sub(r"\s+", " ", (idea or "")).strip().strip(".")
    # "realistic" as a lone quality word adds nothing — drop it; the stack
    # below says it properly with camera/texture language.
    idea = re.sub(r"\b(ultra|super|very|highly)?\s*realistic\b", "", idea,
                  flags=re.I)
    # Hype adjectives describe a feeling, not anything a camera sees; they
    # push models toward the plastic AI look. The stack replaces them with
    # lens, light, texture and one concrete detail.
    idea = re.sub(r"\b(cinematic|hyper-?realistic|8k|4k|ultra[- ]detailed|"
                  r"masterpiece|award[- ]winning|perfect skin|sharp focus|"
                  r"stunning|breathtaking)\b", "", idea, flags=re.I)
    idea = re.sub(r"\s{2,}", " ", idea).strip(" ,.")
    return idea


def enhance_template(idea: str, kind: str = "video", style: str = "fookin_hd",
                     provider: str = "generic") -> Dict[str, Any]:
    """Deterministic enhancement — no keys needed."""
    kind = kind if kind in KINDS else "video"
    style = style if style in STYLES else "fookin_hd"
    provider = provider if provider in PROVIDERS else "generic"
    subject = _clean_idea(idea) or "the subject"

    stack = dict(_COLORING) if kind == "coloring" else dict(_STYLE[style])
    if kind == "image":
        stack["motion"] = "frozen decisive moment, tack-sharp still frame"

    parts = [subject, stack["camera"], stack["lens"], stack["lighting"]]
    if kind == "video":
        parts.append(stack["motion"])
    parts += [stack["texture"], stack["detail"], stack["composition"],
              stack["grade"]]
    if kind == "video" and provider in _PROVIDER_TWEAK:
        parts.append(_PROVIDER_TWEAK[provider])
    if kind != "coloring":
        parts.append("stable identity, consistent face and outfit throughout"
                     if kind == "video" else "consistent character design")

    breakdown = {k: stack[k] for k in
                 ("camera", "lens", "lighting", "motion", "texture",
                  "detail", "composition")}
    return {
        "idea": idea,
        "kind": kind, "style": style, "provider": provider,
        "enhanced_prompt": ", ".join(parts),
        "negative_prompt": _NEGATIVE[kind],
        "breakdown": breakdown,
        "provider_notes": _PROVIDER_NOTES[provider],
        "source": "template",
    }


async def enhance(idea: str, kind: str = "video", style: str = "fookin_hd",
                  provider: str = "generic") -> Dict[str, Any]:
    """OpenRouter rewrite when a key is set; template stack otherwise."""
    base = enhance_template(idea, kind, style, provider)
    if not getattr(settings, "OPENROUTER_API_KEY", None):
        return base
    try:
        from services.llm_service import llm_service
        system = (
            "You are a prompt engineer for AI video/image generators. Rewrite "
            "the user's plain idea into one production-grade prompt using "
            "camera/photography language (shot type, lens, depth of field, "
            "lighting, motion, texture, composition). Never rely on hype words (realistic, cinematic, 8K, "
            "perfect skin) alone; name skin/eye texture, the light source, "
            "and one small concrete imperfection instead. No brand logos or trademarks. Reply with "
            "ONLY a JSON object: {\"enhanced_prompt\": str, "
            "\"negative_prompt\": str, \"breakdown\": {\"camera\": str, "
            "\"lens\": str, \"lighting\": str, \"motion\": str, "
            "\"texture\": str, \"composition\": str}}"
        )
        user = (f"kind={base['kind']} style={base['style']} "
                f"provider={base['provider']}\nidea: {idea}")
        text = await llm_service._generate_openrouter(user, system)
        m = re.search(r"\{.*\}", text, re.S)
        data = json.loads(m.group(0)) if m else {}
        prompt = str(data.get("enhanced_prompt") or "").strip()
        if len(prompt) < 40:
            return base
        breakdown = {k: str((data.get("breakdown") or {}).get(k)
                            or base["breakdown"][k])
                     for k in base["breakdown"]}
        return {**base,
                "enhanced_prompt": prompt,
                "negative_prompt": str(data.get("negative_prompt")
                                       or base["negative_prompt"]),
                "breakdown": breakdown,
                "source": "openrouter"}
    except Exception as e:
        logger.warning(f"Prompt enhance via OpenRouter failed, template: {e}")
        return base


def enhance_sync(idea: str, kind: str = "video", style: str = "fookin_hd",
                 provider: str = "generic") -> str:
    """Prompt string only — for generation call sites (no LLM round-trip)."""
    return enhance_template(idea, kind, style, provider)["enhanced_prompt"]


def enabled() -> bool:
    return bool(getattr(settings, "PROMPT_ENHANCER_ENABLED", True))
