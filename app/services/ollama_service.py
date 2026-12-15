"""
Fookin Clipped Ollama Integration
Script generation and scene planning (routes through llm_service: Ollama or OpenRouter).
"""

import httpx
import json
from typing import Optional, List, Dict, Any
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings
from models.schemas import ProductionScript, Scene, SceneType
from services.llm_service import llm_service


SYSTEM_PROMPT = """You are an expert video production planner and scriptwriter.
Your job is to turn a high-level creative idea into a complete, structured video production script.

Rules:
- Output ONLY valid JSON. No markdown, no explanations.
- Create between 4 and {max_scenes} scenes.
- Each scene must have: order, type, title, narration, visual_description, duration_seconds, transition.
- Narration should be natural spoken English suitable for voiceover.
- Visual descriptions should be detailed enough for image or video generation.
- Total duration should feel balanced (aim for 30-90 seconds unless specified).
- Use cinematic, professional language.
- Scene types: intro, narration, broll, title, transition, outro, custom.
"""

USER_TEMPLATE = """Create a complete video production script for this idea:

Title: {title}
Idea: {prompt}
Style: {style}
Max scenes: {max_scenes}
Target duration (seconds): {target_duration}

Return a JSON object with this exact structure:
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
      "narration": "spoken text for voiceover",
      "visual_description": "detailed visual prompt",
      "duration_seconds": number,
      "background_color": "#000000",
      "text_overlay": "optional string or null",
      "transition": "fade|cut|dissolve"
    }}
  ]
}}
"""


class OllamaService:
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT

    async def is_available(self) -> bool:
        return await llm_service.is_available()

    async def list_models(self) -> List[str]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    return [m["name"] for m in data.get("models", [])]
        except Exception as e:
            logger.warning(f"Failed to list Ollama models: {e}")
        return []

    async def generate(self, prompt: str, system: Optional[str] = None) -> str:
        """Backward-compatible entry; routes via llm_service."""
        return await llm_service.generate(prompt, system=system)

    async def plan_script(
        self,
        title: str,
        prompt: str,
        style: str = "cinematic",
        max_scenes: int = 8,
        target_duration: Optional[float] = None,
    ) -> ProductionScript:
        """
        Use local Ollama to generate a full production script + scene plan.
        """
        system = SYSTEM_PROMPT.format(max_scenes=max_scenes)
        user = USER_TEMPLATE.format(
            title=title,
            prompt=prompt,
            style=style,
            max_scenes=max_scenes,
            target_duration=target_duration or "auto",
        )

        logger.info(
            f"Planning script: '{title}' provider={llm_service.provider} model={llm_service.model_name}"
        )
        raw = await llm_service.generate(user, system=system)

        # Clean potential markdown fences
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON: {e}\nRaw: {raw[:500]}")
            # Fallback minimal script
            return self._fallback_script(title, prompt)

        scenes = []
        for s in data.get("scenes", []):
            try:
                scene = Scene(
                    order=int(s.get("order", len(scenes) + 1)),
                    type=SceneType(s.get("type", "narration")),
                    title=s.get("title", f"Scene {len(scenes)+1}"),
                    narration=s.get("narration", ""),
                    visual_description=s.get("visual_description", ""),
                    duration_seconds=float(s.get("duration_seconds", 5.0)),
                    background_color=s.get("background_color", "#000000"),
                    text_overlay=s.get("text_overlay"),
                    transition=s.get("transition", "fade"),
                )
                scenes.append(scene)
            except Exception as e:
                logger.warning(f"Skipping invalid scene: {e}")

        if not scenes:
            return self._fallback_script(title, prompt)

        total = sum(s.duration_seconds for s in scenes)
        script = ProductionScript(
            title=data.get("title", title),
            description=data.get("description", prompt),
            total_duration=data.get("total_duration", total),
            scenes=sorted(scenes, key=lambda x: x.order),
            style_guide=data.get("style_guide", style),
            music_mood=data.get("music_mood"),
            language=data.get("language", "en"),
        )
        logger.info(f"Script planned: {len(script.scenes)} scenes, ~{script.total_duration:.1f}s")
        return script

    def _fallback_script(self, title: str, prompt: str) -> ProductionScript:
        """Simple deterministic fallback if Ollama fails."""
        scenes = [
            Scene(order=1, type=SceneType.INTRO, title="Introduction",
                  narration=f"Welcome. Today we explore: {title}.",
                  visual_description=f"Cinematic title card with the words '{title}'",
                  duration_seconds=4.0),
            Scene(order=2, type=SceneType.NARRATION, title="Main Content",
                  narration=prompt[:400] or "This is the main narrative content.",
                  visual_description="Dynamic visuals matching the narrative",
                  duration_seconds=12.0),
            Scene(order=3, type=SceneType.OUTRO, title="Closing",
                  narration="Thank you for watching.",
                  visual_description="Elegant end card",
                  duration_seconds=3.0),
        ]
        return ProductionScript(
            title=title,
            description=prompt,
            total_duration=19.0,
            scenes=scenes,
            style_guide="cinematic",
        )


# Global instance
ollama_service = OllamaService()
