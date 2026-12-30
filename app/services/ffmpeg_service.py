"""
Fookin Clipped FFmpeg Rendering Service
Assembles scenes + voiceover into final MP4.
"""

import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple
from loguru import logger

from config.settings import settings
from models.schemas import ProductionScript, Scene


class FFmpegService:
    def __init__(self):
        self.ffmpeg = settings.FFMPEG_PATH
        self.ffprobe = settings.FFPROBE_PATH

    async def is_available(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(
                self.ffmpeg, "-version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False

    async def get_duration(self, media_path: Path) -> float:
        """Return duration in seconds using ffprobe."""
        cmd = [
            self.ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        try:
            return float(stdout.decode().strip())
        except Exception:
            return 0.0

    async def render_video(
        self,
        script: ProductionScript,
        voiceover_path: Path,
        output_path: Path,
        resolution: str = "1080x1920",  # Fookin HD vertical; pass 1920x1080 for landscape
        fps: int = 30,
        work_dir: Optional[Path] = None,
    ) -> Path:
        """
        Full render pipeline:
        1. Generate solid-color or simple title cards for each scene
        2. Concatenate video segments
        3. Mux with voiceover audio
        4. Output final MP4
        """
        work_dir = work_dir or output_path.parent / "work"
        work_dir.mkdir(parents=True, exist_ok=True)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        width, height = map(int, resolution.split("x"))
        logger.info(f"Rendering {len(script.scenes)} scenes → {output_path.name}")

        # 1. Create per-scene video clips (prefer AI clips when present)
        scene_clips: List[Path] = []
        for scene in script.scenes:
            clip_path = work_dir / f"scene_{scene.order:03d}.mp4"
            meta = scene.metadata or {}
            ai_clip = meta.get("ai_clip")
            scene_image = meta.get("image")
            duration = max(scene.duration_seconds, 1.0)

            if ai_clip and Path(ai_clip).exists():
                await self._normalize_clip(
                    Path(ai_clip), clip_path, width, height, fps, duration=duration,
                )
            elif scene_image and Path(scene_image).exists():
                await self._image_to_clip(
                    Path(scene_image), clip_path, width, height, fps, duration=duration,
                    text_overlay=scene.text_overlay or scene.title,
                )
            else:
                await self._create_scene_clip(
                    scene=scene,
                    output=clip_path,
                    width=width,
                    height=height,
                    fps=fps,
                )
            scene_clips.append(clip_path)

        # 2. Concat list
        concat_list = work_dir / "concat.txt"
        with open(concat_list, "w", encoding="utf-8") as f:
            for clip in scene_clips:
                f.write(f"file '{clip.resolve()}'\n")

        # 3. Concat video (no audio yet)
        concat_video = work_dir / "concat_video.mp4"
        await self._run([
            self.ffmpeg, "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(concat_video),
        ])

        # 4. Mux with voiceover
        # First ensure voiceover duration roughly matches
        await self._run([
            self.ffmpeg, "-y",
            "-i", str(concat_video),
            "-i", str(voiceover_path),
            "-c:v", settings.DEFAULT_CODEC,
            "-preset", settings.PRESET,
            "-crf", "18", "-maxrate", "12M", "-bufsize", "24M",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", settings.DEFAULT_AUDIO_CODEC,
            "-b:a", settings.DEFAULT_AUDIO_BITRATE,
            "-shortest",                    # end when shortest stream ends
            "-movflags", "+faststart",
            str(output_path),
        ])

        # 5. Generate thumbnail
        thumb_path = output_path.with_suffix(".jpg")
        await self._generate_thumbnail(output_path, thumb_path)

        logger.info(f"Render complete: {output_path} ({output_path.stat().st_size // 1024} KB)")
        return output_path

    async def _normalize_clip(
        self,
        source: Path,
        output: Path,
        width: int,
        height: int,
        fps: int,
        duration: float,
    ):
        """Scale/pad an existing clip (e.g. AI-generated) to target size and duration."""
        await self._run([
            self.ffmpeg, "-y",
            "-i", str(source),
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,unsharp=5:5:0.6:5:5:0.0,fps={fps}",
            "-t", str(duration),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-maxrate", "12M", "-bufsize", "24M",
            "-pix_fmt", "yuv420p",
            "-an",
            str(output),
        ])


    async def _image_to_clip(
        self,
        image_path: Path,
        output: Path,
        width: int,
        height: int,
        fps: int,
        duration: float,
        text_overlay: str = None,
    ):
        """Ken Burns-style motion from a still image + optional text."""
        # Slow zoom for cinematic feel
        vf = (
            f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
            f"crop={width*2}:{height*2},"
            f"zoompan=z='min(zoom+0.0008,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={int(duration * fps)}:s={width}x{height}:fps={fps}"
        )
        if text_overlay:
            safe = (
                text_overlay.replace(":", "\\:")
                .replace("'", "\\'")
                .replace("%", "%%")
            )[:80]
            vf += (
                f",drawtext=text='{safe}':fontsize=36:fontcolor=white:"
                f"x=(w-text_w)/2:y=h-th-40:box=1:boxcolor=black@0.45:boxborderw=12"
            )

        await self._run([
            self.ffmpeg, "-y",
            "-loop", "1",
            "-i", str(image_path),
            "-vf", vf,
            "-t", str(duration),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-an",
            str(output),
        ])

    async def _create_scene_clip(
        self,
        scene: Scene,
        output: Path,
        width: int,
        height: int,
        fps: int,
    ):
        """Create a simple colored slide with optional centered text."""
        duration = max(scene.duration_seconds, 1.0)
        bg = scene.background_color or "#000000"
        # Convert #RRGGBB → 0xRRGGBB for FFmpeg
        color = bg.replace("#", "0x")

        text = scene.text_overlay or scene.title or ""
        # Escape special chars for drawtext
        safe_text = text.replace(":", "\\:").replace("'", "\\'").replace("%", "%%")

        vf_parts = [f"color=c={color}:s={width}x{height}:d={duration}"]

        if safe_text:
            # Simple centered white text
            drawtext = (
                f"drawtext=text='{safe_text}':"
                f"fontsize=48:fontcolor=white:"
                f"x=(w-text_w)/2:y=(h-text_h)/2:"
                f"box=1:boxcolor=black@0.4:boxborderw=20"
            )
            filter_complex = f"color=c={color}:s={width}x{height}:d={duration}[bg];[bg]{drawtext}"
            cmd = [
                self.ffmpeg, "-y",
                "-f", "lavfi",
                "-i", f"color=c={color}:s={width}x{height}:d={duration}",
                "-vf", drawtext,
                "-c:v", "libx264",
                "-tune", "stillimage",
                "-pix_fmt", "yuv420p",
                "-r", str(fps),
                "-t", str(duration),
                str(output),
            ]
        else:
            cmd = [
                self.ffmpeg, "-y",
                "-f", "lavfi",
                "-i", f"color=c={color}:s={width}x{height}:d={duration}",
                "-c:v", "libx264",
                "-tune", "stillimage",
                "-pix_fmt", "yuv420p",
                "-r", str(fps),
                "-t", str(duration),
                str(output),
            ]

        await self._run(cmd)

    async def _generate_thumbnail(self, video_path: Path, thumb_path: Path, at_sec: float = 1.0):
        await self._run([
            self.ffmpeg, "-y",
            "-ss", str(at_sec),
            "-i", str(video_path),
            "-vframes", "1",
            "-q:v", "2",
            str(thumb_path),
        ])

    async def _run(self, cmd: List[str]) -> Tuple[str, str]:
        logger.debug(f"FFmpeg: {' '.join(cmd[:6])}...")
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            err = stderr.decode(errors="replace")[-1500:]
            raise RuntimeError(f"FFmpeg failed (code {proc.returncode}):\n{err}")
        return stdout.decode(), stderr.decode()


# Global instance
ffmpeg_service = FFmpegService()
