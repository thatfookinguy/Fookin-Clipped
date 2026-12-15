"""
Fookin Clipped Engine — script / scene planning.
Routes all generation through llm_service (Ollama or OpenRouter).
"""

from __future__ import annotations

import json
from typing import Optional, List, Any

from loguru import logger

from services.llm_service import llm_service

try:
    from models.schemas import ProductionScript, Scene, SceneType
except Exception:
    ProductionScript = None  # type: ignore
    Scene = None  # type: ignore
    SceneType = None  # type: ignore


SYSTEM_PROMPT = """You are an expert video production planner and scriptwriter.
Turn a creative idea into a structured video production script.
Output ONLY valid JSON. No markdown fences.
Create between 4 and {max_scenes} scenes.
Each scene: order, type, title, narration, visual_description, duration_seconds, transition.
Scene types: intro, narration, broll, title, transition, outro, custom.
"""

USER_TEMPLATE = """Create a complete video production script:

Title: {title}
Idea: {prompt}
Style: {style}
Max scenes: {max_scenes}
Target duration (seconds): {target_duration}

Return JSON:
{{
  "title": "string",
  "description": "string",
  "total_duration": number,
  "style_guide": "string",
  "music_mood": "string or null",
  "language": "en",
  "scenes": [
    {{
      "order": 1,
      "type": "intro|narration|broll|title|transition|outro|custom",
      "title": "string",
      "narration": "spoken voiceover",
      "visual_description": "detailed visual prompt",
      "duration_seconds": number,
      "background_color": "#000000",
      "text_overlay": null,
      "transition": "fade|cut|dissolve"
    }}
  ]
}}
"""


class OllamaService:
    """Name kept for compatibility; backend is llm_service provider."""

    async def is_available(self) -> bool:
        return await llm_service.is_available()

    async def list_models(self) -> List[str]:
        return await llm_service.list_models()

    async def generate(self, prompt: str, system: Optional[str] = None) -> str:
        return await llm_service.generate(prompt, system=system)

    async def plan_script(
        self,
        title: str,
        prompt: str,
        style: str = "cinematic",
        max_scenes: int = 8,
        target_duration: Optional[float] = None,
    ) -> Any:
        system = SYSTEM_PROMPT.format(max_scenes=max_scenes)
        user = USER_TEMPLATE.format(
            title=title,
            prompt=prompt,
            style=style,
            max_scenes=max_scenes,
            target_duration=target_duration or "auto",
        )
        logger.info(
            f"Planning script '{title}' provider={llm_service.provider} model={llm_service.model_name}"
        )
        raw = await llm_service.generate(user, system=system)

        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(
                lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
            )
        cleaned = cleaned.strip()

        try:
            start = cleaned.index("{")
            end = cleaned.rindex("}") + 1
            data = json.loads(cleaned[start:end])
        except Exception as e:
            logger.error(f"Script JSON parse failed: {e}\nraw={raw[:400]}")
            raise RuntimeError(f"Failed to parse script JSON: {e}") from e

        if ProductionScript is None:
            return data

        scenes = []
        for s in data.get("scenes") or []:
            st = s.get("type") or "narration"
            try:
                st_enum = SceneType(st) if SceneType else st
            except Exception:
                st_enum = st
            scenes.append(
                Scene(
                    order=int(s.get("order") or len(scenes) + 1),
                    type=st_enum,
                    title=s.get("title") or f"Scene {len(scenes)+1}",
                    narration=s.get("narration") or "",
                    visual_description=s.get("visual_description") or "",
                    duration_seconds=float(s.get("duration_seconds") or 5),
                    background_color=s.get("background_color") or "#000000",
                    text_overlay=s.get("text_overlay"),
                    transition=s.get("transition") or "fade",
                )
            )

        return ProductionScript(
            title=data.get("title") or title,
            description=data.get("description") or "",
            total_duration=float(data.get("total_duration") or sum(x.duration_seconds for x in scenes)),
            style_guide=data.get("style_guide") or style,
            music_mood=data.get("music_mood"),
            language=data.get("language") or "en",
            scenes=scenes,
        )


ollama_service = OllamaService()
