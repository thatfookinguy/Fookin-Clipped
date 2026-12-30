"""
Fookin Clipped AI Clipping Engine (MVP)

Flow:
  1. Ingest local file or URL (yt-dlp / HTTP)
  2. Extract audio → transcribe (OpenAI Whisper when keyed)
  3. Segment + LLM highlight scoring
  4. Cut 15–30s assembly with FFmpeg
  5. Generate title, hashtags, description
  6. Optional Polly voiceover bed (intro line)
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from loguru import logger

from config.settings import settings
from services.llm_service import llm_service
from services.voice_service import voice_service


class ClippingService:
    def __init__(self):
        self.ffmpeg = settings.FFMPEG_PATH
        self.ffprobe = settings.FFPROBE_PATH

    # ── public orchestrator ───────────────────────────────────────
    async def process_clip_job(
        self,
        job_id: str,
        work_dir: Path,
        source_url: Optional[str],
        source_path: Optional[str],
        target_min: float = 15.0,
        target_max: float = 30.0,
        max_highlights: int = 5,
        add_voiceover: bool = False,
        voice: Optional[str] = None,
        niche: Optional[str] = None,
        title_hint: Optional[str] = None,
        progress_cb=None,
    ) -> Dict[str, Any]:
        work_dir.mkdir(parents=True, exist_ok=True)

        async def prog(status: str, p: float, **extra):
            if progress_cb:
                await progress_cb(status, p, **extra)

        await prog("ingesting", 0.05)
        video_path = await self.ingest(source_url, source_path, work_dir)
        duration = await self.probe_duration(video_path)
        logger.info(f"[{job_id}] source ready {video_path.name} duration={duration:.1f}s")

        await prog("transcribing", 0.15)
        transcript = await self.transcribe(video_path, work_dir)
        segments = transcript.get("segments") or []
        logger.info(f"[{job_id}] transcript segments={len(segments)}")

        await prog("highlighting", 0.35)
        visual = {"scenes": [], "audio_peaks": [], "vision": []}
        if getattr(settings, "ENABLE_VISUAL_HIGHLIGHTS", True):
            visual["scenes"] = await self.detect_scenes(video_path, work_dir)
            visual["audio_peaks"] = await self.detect_audio_peaks(video_path, work_dir, duration)
            logger.info(
                f"[{job_id}] visual scenes={len(visual['scenes'])} "
                f"audio_peaks={len(visual['audio_peaks'])}"
            )
            if getattr(settings, "ENABLE_VISION_RANKING", False):
                visual["vision"] = await self.vision_rank_moments(
                    video_path, work_dir, duration, niche=niche, title_hint=title_hint
                )
                logger.info(f"[{job_id}] vision candidates={len(visual['vision'])}")

        await prog("highlighting", 0.45)
        highlights = await self.select_highlights(
            segments,
            full_text=transcript.get("text", ""),
            source_duration=duration,
            target_min=target_min,
            target_max=target_max,
            max_highlights=max_highlights,
            niche=niche,
            title_hint=title_hint,
            visual=visual,
        )
        if not highlights:
            highlights = self._fallback_highlights(duration, target_min, target_max)

        await prog("clipping", 0.55)
        # Hook-first: open on the strongest moment, keep the rest in order.
        if len(highlights) > 1:
            best = max(range(len(highlights)),
                       key=lambda i: float(highlights[i].get("score") or 0))
            if best:
                highlights = [highlights[best]] + highlights[:best] + highlights[best+1:]
        # Attach transcript text to each highlight for captions
        highlights = self._attach_caption_text(highlights, segments)
        assembled = work_dir / "highlight_raw.mp4"
        caption_cues = await self.cut_and_concat(
            video_path, highlights, assembled, work_dir
        )

        meta = await self.generate_package(
            transcript_text=transcript.get("text", ""),
            highlights=highlights,
            niche=niche,
            title_hint=title_hint,
        )

        # Burn captions + hook title overlay onto assembled timeline
        captioned = work_dir / "highlight_captioned.mp4"
        srt_path = work_dir / "captions.srt"
        await self.write_srt(caption_cues, srt_path)
        await self.burn_captions(assembled, srt_path, captioned, cues=caption_cues,
                                 hook_text=meta.get("title") or title_hint)

        await prog("clipping", 0.72)
        video_for_final = captioned if captioned.exists() else assembled
        if add_voiceover and meta.get("voiceover_line"):
            await prog("voiceover", 0.78)
            vo_path = work_dir / "clip_vo.mp3"
            await voice_service.synthesize(
                text=meta["voiceover_line"],
                output_path=vo_path,
                voice=voice or settings.DEFAULT_VOICE,
            )
            mixed = work_dir / "highlight_mixed.mp4"
            await self.mux_optional_vo(video_for_final, vo_path, mixed)
            video_for_final = mixed

        # Always export portable social masters (TikTok / IG / FB)
        final_path = settings.OUTPUT_DIR / f"{job_id}.mp4"
        social_paths = await self.export_social_pack(
            video_for_final, final_path, work_dir
        )

        # Multi-clip: every highlight also exported as its own ranked clip,
        # like Opus/Klap — one long video in, up to N shorts out.
        clips = await self.export_individual_clips(
            video_path, highlights, job_id, work_dir, meta)

        # thumbnail from primary vertical
        thumb = final_path.with_suffix(".jpg")
        await self._thumbnail(final_path, thumb)

        # package sidecar
        package = {
            "title": meta.get("title") or title_hint or "Highlight Clip",
            "description": meta.get("description") or "",
            "hashtags": meta.get("hashtags") or [],
            "highlights": highlights,
            "captions": caption_cues,
            "captions_srt": str(srt_path) if srt_path.exists() else None,
            "source_duration": duration,
            "output_duration": await self.probe_duration(final_path),
            "voiceover_line": meta.get("voiceover_line"),
            "transcript_preview": (transcript.get("text") or "")[:2000],
            "platforms": {
                "tiktok": {
                    "file": social_paths.get("vertical"),
                    "aspect": "9:16",
                    "resolution": "1080x1920",
                    "max_caption_chars": 2200,
                },
                "instagram_reels": {
                    "file": social_paths.get("vertical"),
                    "aspect": "9:16",
                    "resolution": "1080x1920",
                    "max_caption_chars": 2200,
                },
                "facebook_reels": {
                    "file": social_paths.get("vertical"),
                    "aspect": "9:16",
                    "resolution": "1080x1920",
                    "max_caption_chars": 2200,
                },
                "instagram_feed": {
                    "file": social_paths.get("square"),
                    "aspect": "1:1",
                    "resolution": "1080x1080",
                },
            },
            "exports": social_paths,
            "clips": clips,
            "portable": {
                "codec": "h264+aac",
                "pixel_format": "yuv420p",
                "faststart": True,
                "container": "mp4",
            },
        }
        package_path = work_dir / "package.json"
        package_path.write_text(json.dumps(package, indent=2), encoding="utf-8")

        await prog("completed", 1.0)
        return {
            "video_path": str(final_path),
            "thumbnail_path": str(thumb) if thumb.exists() else None,
            "package": package,
            "package_path": str(package_path),
        }

    # ── ingest ────────────────────────────────────────────────────
    async def ingest(
        self,
        source_url: Optional[str],
        source_path: Optional[str],
        work_dir: Path,
    ) -> Path:
        if source_path:
            src = Path(source_path)
            if not src.exists():
                raise FileNotFoundError(f"source_path not found: {source_path}")
            dest = work_dir / f"source{src.suffix or '.mp4'}"
            if src.resolve() != dest.resolve():
                shutil.copy2(src, dest)
            return dest

        if not source_url:
            raise ValueError("Provide source_url or source_path")

        dest = work_dir / "source.mp4"
        # Prefer yt-dlp for page URLs (YouTube, etc.)
        if self._looks_like_page_url(source_url) and shutil.which(settings.YT_DLP_PATH):
            await self._ytdlp_download(source_url, dest)
            return dest

        # Direct media URL
        async with httpx.AsyncClient(timeout=300.0, follow_redirects=True) as client:
            async with client.stream("GET", source_url) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as f:
                    async for chunk in resp.aiter_bytes():
                        f.write(chunk)
        if dest.stat().st_size < 1000:
            raise RuntimeError("Downloaded file is empty or too small")
        return dest

    def _looks_like_page_url(self, url: str) -> bool:
        u = url.lower()
        return any(
            x in u
            for x in (
                "youtube.com",
                "youtu.be",
                "vimeo.com",
                "tiktok.com",
                "twitter.com",
                "x.com",
                "facebook.com",
            )
        )

    async def _ytdlp_download(self, url: str, dest: Path):
        # yt-dlp writes with template; force mp4 merge when possible
        out_template = str(dest.with_suffix("")) + ".%(ext)s"
        cmd = [
            settings.YT_DLP_PATH,
            "-f",
            "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
            "--merge-output-format",
            "mp4",
            "-o",
            out_template,
            "--no-playlist",
            url,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"yt-dlp failed: {stderr.decode()[:800]}")
        # find produced file
        matches = list(dest.parent.glob(dest.stem + ".*"))
        if not matches:
            raise RuntimeError("yt-dlp finished but no file found")
        produced = matches[0]
        if produced != dest:
            produced.rename(dest)

    # ── probe / ffmpeg helpers ────────────────────────────────────
    async def probe_duration(self, path: Path) -> float:
        cmd = [
            self.ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, _ = await proc.communicate()
        try:
            return float(out.decode().strip())
        except Exception:
            return 0.0

    async def _run(self, cmd: List[str]):
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(err.decode()[:1000])

    async def _thumbnail(self, video: Path, thumb: Path):
        cmd = [
            self.ffmpeg,
            "-y",
            "-ss",
            "0.5",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(thumb),
        ]
        try:
            await self._run(cmd)
        except Exception as e:
            logger.warning(f"thumbnail failed: {e}")

    # ── transcription ─────────────────────────────────────────────
    async def _whisper_modal(self, audio: Path) -> Dict[str, Any]:
        import base64
        payload = {"audio_base64": base64.b64encode(audio.read_bytes()).decode()}
        headers = {}
        if getattr(settings, "MODAL_PROXY_KEY", "") and getattr(settings, "MODAL_PROXY_SECRET", ""):
            headers = {"Modal-Key": settings.MODAL_PROXY_KEY,
                       "Modal-Secret": settings.MODAL_PROXY_SECRET}
        async with httpx.AsyncClient(timeout=1800) as client:
            r = await client.post(settings.MODAL_TRANSCRIBE_URL, json=payload, headers=headers)
            r.raise_for_status()
            return r.json()

    async def transcribe(self, video_path: Path, work_dir: Path) -> Dict[str, Any]:
        provider = (settings.WHISPER_PROVIDER or "none").lower()
        api_key = settings.OPENAI_API_KEY or settings.IMAGE_API_KEY

        audio = work_dir / "audio.mp3"
        await self._run(
            [
                self.ffmpeg,
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-b:a",
                "64k",
                str(audio),
            ]
        )

        if getattr(settings, "MODAL_TRANSCRIBE_URL", ""):
            try:
                return await self._whisper_modal(audio)
            except Exception as e:
                logger.warning(f"Modal transcribe failed ({e}); falling back to local")
        if provider == "openai" and api_key:
            return await self._whisper_openai(audio, api_key)
        if provider in ("local", "faster-whisper", "openai"):
            try:
                return await asyncio.to_thread(self._whisper_local, audio)
            except Exception as e:
                logger.warning(f"Local faster-whisper unavailable ({e}); pseudo-segments")

        # Offline fallback: coarse time windows (no real words)
        logger.warning("No Whisper API key — using duration windows as pseudo-segments")
        duration = await self.probe_duration(video_path)
        segs = []
        step = 8.0
        t = 0.0
        i = 0
        while t < duration:
            end = min(t + step, duration)
            segs.append(
                {
                    "id": i,
                    "start": t,
                    "end": end,
                    "text": f"[segment {i+1} {t:.1f}-{end:.1f}s]",
                }
            )
            t = end
            i += 1
        return {"text": " ".join(s["text"] for s in segs), "segments": segs}

    def _whisper_local(self, audio_path: Path) -> Dict[str, Any]:
        """Local transcription via faster-whisper (no API key). Model via
        WHISPER_LOCAL_MODEL env (tiny/base/small...), default base."""
        import os
        from faster_whisper import WhisperModel
        model_name = os.environ.get("WHISPER_LOCAL_MODEL", "base")
        if getattr(self, "_fw_model", None) is None or self._fw_name != model_name:
            self._fw_model = WhisperModel(model_name, device="cpu", compute_type="int8")
            self._fw_name = model_name
        # Decode via ffmpeg to raw PCM: avoids PyAV version incompatibilities
        # in faster-whisper's bundled decoder.
        import subprocess as _sp
        import numpy as _np
        raw = _sp.run([self.ffmpeg, "-v", "error", "-i", str(audio_path),
                       "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                      capture_output=True, check=True).stdout
        audio_np = _np.frombuffer(raw, dtype=_np.float32)
        segs_iter, _info = self._fw_model.transcribe(audio_np, vad_filter=True)
        segments = [{"id": i, "start": float(s.start), "end": float(s.end),
                     "text": s.text.strip()} for i, s in enumerate(segs_iter) if s.text.strip()]
        return {"text": " ".join(s["text"] for s in segments), "segments": segments}

    async def _whisper_openai(self, audio_path: Path, api_key: str) -> Dict[str, Any]:
        # OpenAI audio transcriptions with verbose_json for timestamps
        headers = {"Authorization": f"Bearer {api_key}"}
        data = {
            "model": settings.WHISPER_MODEL or "whisper-1",
            "response_format": "verbose_json",
            "timestamp_granularities[]": "segment",
        }
        if settings.WHISPER_LANGUAGE:
            data["language"] = settings.WHISPER_LANGUAGE

        async with httpx.AsyncClient(timeout=600.0) as client:
            with open(audio_path, "rb") as f:
                files = {"file": (audio_path.name, f, "audio/mpeg")}
                resp = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers=headers,
                    data=data,
                    files=files,
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"Whisper API error {resp.status_code}: {resp.text[:500]}")
            payload = resp.json()

        segments = []
        for i, s in enumerate(payload.get("segments") or []):
            segments.append(
                {
                    "id": i,
                    "start": float(s.get("start", 0)),
                    "end": float(s.get("end", 0)),
                    "text": (s.get("text") or "").strip(),
                }
            )
        return {"text": (payload.get("text") or "").strip(), "segments": segments}

    # ── highlight selection ───────────────────────────────────────

    # ── visual / frame-aware signals ──────────────────────────────
    async def detect_scenes(self, video_path: Path, work_dir: Path) -> List[Dict[str, Any]]:
        """FFmpeg scene-change timestamps (hard cuts / big visual shifts)."""
        threshold = float(getattr(settings, "SCENE_THRESHOLD", 0.35))
        cmd = [
            self.ffmpeg, "-i", str(video_path),
            "-filter:v", f"select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, err = await proc.communicate()
        text = err.decode(errors="ignore")
        times = []
        for line in text.splitlines():
            if "pts_time:" not in line:
                continue
            try:
                part = line.split("pts_time:")[1].split()[0]
                t = float(part)
                if not times or t - times[-1] > 0.8:
                    times.append(t)
            except Exception:
                continue
        # Turn change points into short windows
        out = []
        for t in times[:40]:
            start = max(0.0, t - 0.4)
            end = t + 2.8
            out.append({
                "start": start,
                "end": end,
                "score": 0.55,
                "source": "scene",
                "reason": f"scene change @ {t:.1f}s",
            })
        return out

    async def detect_audio_peaks(
        self, video_path: Path, work_dir: Path, duration: float
    ) -> List[Dict[str, Any]]:
        """RMS energy peaks on a downmixed mono track (cheers, emphasis, drops)."""
        wav = work_dir / "energy.wav"
        await self._run([
            self.ffmpeg, "-y", "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "8000", "-f", "wav", str(wav),
        ])
        try:
            import wave
            import numpy as np
            with wave.open(str(wav), "rb") as w:
                sr = w.getframerate()
                n = w.getnframes()
                raw = w.readframes(n)
                width = w.getsampwidth()
            if width == 2:
                audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
            else:
                audio = np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0
            if audio.size == 0:
                return []
            win = max(1, int(sr * 0.75))  # 0.75s windows
            hop = max(1, int(sr * 0.25))
            scores = []
            for i in range(0, max(1, audio.size - win), hop):
                chunk = audio[i : i + win]
                rms = float(np.sqrt(np.mean(chunk ** 2)) + 1e-6)
                t = i / float(sr)
                scores.append((t, rms))
            if not scores:
                return []
            rms_vals = np.array([s[1] for s in scores])
            thresh = float(np.percentile(rms_vals, 85))
            top_k = int(getattr(settings, "AUDIO_PEAK_TOP_K", 8))
            candidates = [(t, r) for t, r in scores if r >= thresh]
            candidates.sort(key=lambda x: x[1], reverse=True)
            picked = []
            for t, r in candidates:
                if any(abs(t - p["start"]) < 2.5 for p in picked):
                    continue
                start = max(0.0, t - 0.5)
                end = min(duration, t + 3.0)
                norm = min(1.0, r / (float(np.max(rms_vals)) + 1e-6))
                picked.append({
                    "start": start,
                    "end": end,
                    "score": 0.45 + 0.4 * norm,
                    "source": "audio",
                    "reason": f"audio peak @ {t:.1f}s",
                })
                if len(picked) >= top_k:
                    break
            return picked
        except Exception as e:
            logger.warning(f"audio peak detection failed: {e}")
            return []

    async def vision_rank_moments(
        self,
        video_path: Path,
        work_dir: Path,
        duration: float,
        niche: Optional[str] = None,
        title_hint: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Sample frames and ask a vision-capable OpenRouter model which moments
        look like highlights. Requires ENABLE_VISION_RANKING=true and OPENROUTER_API_KEY.
        """
        if not settings.OPENROUTER_API_KEY:
            logger.warning("Vision ranking skipped — OPENROUTER_API_KEY not set")
            return []
        n = int(getattr(settings, "VISION_MAX_FRAMES", 6))
        times = []
        if duration <= 0:
            return []
        for i in range(n):
            times.append((i + 0.5) * duration / n)

        frames_dir = work_dir / "vision_frames"
        frames_dir.mkdir(exist_ok=True)
        images_b64 = []
        used_times = []
        import base64
        for i, t in enumerate(times):
            fp = frames_dir / f"f_{i:02d}.jpg"
            try:
                await self._run([
                    self.ffmpeg, "-y", "-ss", f"{t:.2f}", "-i", str(video_path),
                    "-frames:v", "1", "-q:v", "5", str(fp),
                ])
                if fp.exists() and fp.stat().st_size > 500:
                    images_b64.append(base64.b64encode(fp.read_bytes()).decode("ascii"))
                    used_times.append(t)
            except Exception:
                continue
        if not images_b64:
            return []

        model = getattr(settings, "VISION_MODEL", "google/gemini-2.0-flash-001")
        content = [
            {
                "type": "text",
                "text": (
                    "You are a short-form video editor. These frames are sampled from a source video "
                    f"(duration {duration:.0f}s). Niche: {niche or 'general'}. "
                    f"Title hint: {title_hint or 'n/a'}. "
                    "Pick the best highlight moments for a 15-30s vertical clip. "
                    "Return STRICT JSON: {\"highlights\":[{\"start\":float,\"end\":float,\"score\":0-1,\"reason\":str}]}. "
                    "start/end in seconds on the source timeline. Prefer action, emotion, clear subjects, "
                    "product visibility, reactions. Max 4 highlights, each 2.5-6s."
                ),
            }
        ]
        for b64 in images_b64:
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
            })
        # annotate times for the model
        content[0]["text"] += " Frame sample times (seconds): " + ", ".join(
            f"{t:.1f}" for t in used_times
        )

        headers = {
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://fookin-clipped.local",
            "X-Title": "Fookin Clipped Vision Highlights",
        }
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": content}],
            "temperature": 0.3,
            "max_tokens": 800,
        }
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload,
                )
            if resp.status_code >= 400:
                logger.warning(f"Vision API {resp.status_code}: {resp.text[:300]}")
                return []
            raw = resp.json()["choices"][0]["message"]["content"]
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            data = json.loads(cleaned)
            out = []
            for h in data.get("highlights") or []:
                start = float(h["start"])
                end = float(h["end"])
                if end <= start:
                    continue
                out.append({
                    "start": max(0.0, start),
                    "end": min(duration, end),
                    "score": float(h.get("score", 0.6)),
                    "source": "vision",
                    "reason": h.get("reason", "vision pick"),
                    "text": "",
                })
            return out
        except Exception as e:
            logger.warning(f"Vision ranking failed: {e}")
            return []

    async def select_highlights(
        self,
        segments: List[Dict[str, Any]],
        full_text: str,
        source_duration: float,
        target_min: float,
        target_max: float,
        max_highlights: int,
        niche: Optional[str],
        title_hint: Optional[str],
        visual: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        visual = visual or {}
        visual_candidates = []
        for key in ("vision", "scenes", "audio_peaks"):
            for c in visual.get(key) or []:
                visual_candidates.append(dict(c))

        if not segments and not visual_candidates:
            return self._fallback_highlights(source_duration, target_min, target_max)

        # Build compact list for LLM
        lines = []
        for s in segments[:80]:
            lines.append(f"[{s['start']:.1f}-{s['end']:.1f}] {s.get('text','')}")
        listing = "\n".join(lines)

        system = (
            "You are a short-form video editor. Select the strongest highlight moments "
            "from a transcript for a vertical social clip. "
            "Return STRICT JSON only with key highlights: array of objects "
            "{start, end, score, reason}. "
            f"Total selected duration must be between {target_min} and {target_max} seconds. "
            f"At most {max_highlights} segments. Prefer hooks, emotion, clear statements, "
            "surprises, and complete thoughts. start/end must match transcript times."
        )
        user = (
            f"Niche: {niche or 'general'}\n"
            f"Title hint: {title_hint or 'n/a'}\n"
            f"Source duration: {source_duration:.1f}s\n"
            f"Transcript segments:\n{listing}\n"
        )

        out: List[Dict[str, Any]] = []
        try:
            raw = await llm_service.generate(user, system=system)
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines2 = cleaned.split("\n")
                cleaned = "\n".join(
                    lines2[1:-1] if lines2[-1].strip() == "```" else lines2[1:]
                )
            data = json.loads(cleaned)
            picks = data.get("highlights") or data if isinstance(data, list) else []
            out = []
            total = 0.0
            for h in picks:
                try:
                    start = float(h["start"])
                    end = float(h["end"])
                    if end <= start:
                        continue
                    dur = end - start
                    if total + dur > target_max + 2:
                        continue
                    out.append(
                        {
                            "start": max(0.0, start),
                            "end": min(source_duration, end),
                            "score": float(h.get("score", 0.5)),
                            "reason": h.get("reason", ""),
                            "text": h.get("text", ""),
                        }
                    )
                    total += dur
                    if len(out) >= max_highlights or total >= target_min:
                        if total >= target_min:
                            break
                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"LLM highlight selection failed: {e}")
            out = self._heuristic_picks(segments, target_min, target_max, max_highlights)

        merged = self._merge_highlight_candidates(
            transcript_picks=out,
            visual_candidates=visual_candidates,
            source_duration=source_duration,
            target_min=target_min,
            target_max=target_max,
            max_highlights=max_highlights,
        )
        if merged:
            return merged
        return self._fallback_highlights(source_duration, target_min, target_max)

    def _heuristic_picks(self, segments, target_min, target_max, max_highlights):
        """No-LLM fallback: score transcript segments by hook language."""
        hooks = ("secret","never","always","stop","huge","money","mistake","truth",
                 "nobody","doubled","profit","watch","best","worst","free","how")
        scored = []
        for s in segments:
            text = (s.get("text") or "").lower()
            score = 0.4 + 0.12 * sum(1 for h in hooks if h in text)
            if "?" in text or "!" in text: score += 0.1
            scored.append({"start": float(s["start"]), "end": float(s["end"]),
                           "score": min(score, 0.95), "reason": "heuristic hook score",
                           "text": s.get("text") or "", "source": "transcript"})
        scored.sort(key=lambda x: -x["score"])
        chosen, total = [], 0.0
        for h in scored:
            dur = h["end"] - h["start"]
            if total + dur > target_max + 2: continue
            chosen.append(h); total += dur
            if len(chosen) >= max_highlights or total >= target_min: break
        return sorted(chosen, key=lambda x: x["start"])

    def _merge_highlight_candidates(
        self,
        transcript_picks: List[Dict[str, Any]],
        visual_candidates: List[Dict[str, Any]],
        source_duration: float,
        target_min: float,
        target_max: float,
        max_highlights: int,
    ) -> List[Dict[str, Any]]:
        """Blend text + scene + audio + vision picks into a 15–30s set."""
        pool: List[Dict[str, Any]] = []
        for h in transcript_picks:
            hh = dict(h)
            hh["score"] = float(hh.get("score", 0.7)) + 0.15
            hh["source"] = hh.get("source") or "transcript"
            pool.append(hh)
        for h in visual_candidates:
            pool.append(dict(h))
        if not pool:
            return []
        pool.sort(key=lambda x: float(x.get("score", 0)), reverse=True)
        chosen: List[Dict[str, Any]] = []
        total = 0.0
        for h in pool:
            start = max(0.0, float(h["start"]))
            end = min(source_duration, float(h["end"]))
            if end - start < 1.0:
                end = min(source_duration, start + 2.5)
            if any(not (end <= c["start"] + 0.3 or start >= c["end"] - 0.3) for c in chosen):
                continue
            dur = end - start
            if total + dur > target_max + 1.5:
                continue
            chosen.append({
                "start": start,
                "end": end,
                "score": float(h.get("score", 0.5)),
                "reason": h.get("reason") or h.get("source") or "",
                "text": h.get("text") or "",
                "source": h.get("source") or "mixed",
            })
            total += dur
            if len(chosen) >= max_highlights and total >= target_min:
                break
            if total >= target_max:
                break
        chosen.sort(key=lambda x: x["start"])
        return chosen

    def _fallback_highlights(
        self, duration: float, target_min: float, target_max: float
    ) -> List[Dict[str, Any]]:
        """Take a mid-video window when scoring fails."""
        span = min(target_max, max(target_min, min(duration, 25.0)))
        start = max(0.0, (duration - span) / 3.0)
        end = min(duration, start + span)
        return [{"start": start, "end": end, "score": 0.3, "reason": "fallback window", "text": ""}]

    # ── cut + concat ──────────────────────────────────────────────
    def _attach_caption_text(
        self,
        highlights: List[Dict[str, Any]],
        segments: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Fill highlight text from overlapping transcript segments."""
        out = []
        for h in highlights:
            if (h.get("text") or "").strip() and not str(h.get("text")).startswith("["):
                out.append(h)
                continue
            texts = []
            for s in segments:
                # overlap
                if s["end"] <= h["start"] or s["start"] >= h["end"]:
                    continue
                tx = (s.get("text") or "").strip()
                if tx:
                    texts.append(tx)
            nh = dict(h)
            nh["text"] = " ".join(texts).strip() or nh.get("reason") or ""
            out.append(nh)
        return out

    async def cut_and_concat(
        self,
        source: Path,
        highlights: List[Dict[str, Any]],
        output: Path,
        work_dir: Path,
    ) -> List[Dict[str, Any]]:
        """Cut parts, concat, return caption cues on the *output* timeline."""
        parts_dir = work_dir / "parts"
        parts_dir.mkdir(parents=True, exist_ok=True)
        part_files = []
        caption_cues: List[Dict[str, Any]] = []
        cursor = 0.0

        for i, h in enumerate(highlights):
            part = parts_dir / f"part_{i:02d}.mp4"
            cmd = [
                self.ffmpeg, "-y",
                "-ss", str(h["start"]),
                "-to", str(h["end"]),
                "-i", str(source),
                "-c:v", "libx264",
                "-preset", str(getattr(settings, "INTERMEDIATE_PRESET", "veryfast")),
                "-crf", str(getattr(settings, "INTERMEDIATE_CRF", 23)),
                "-pix_fmt", "yuv420p",
                "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.3:stop_periods=-1:stop_threshold=-45dB:stop_silence=0.6,loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(part),
            ]
            await self._run(cmd)
            part_files.append(part)

            part_dur = max(0.05, float(h["end"]) - float(h["start"]))
            text = (h.get("text") or "").strip()
            if text and not text.startswith("["):
                # Split long lines into ~8 word chunks for readability
                words = text.split()
                chunk_n = 8
                n_chunks = max(1, (len(words) + chunk_n - 1) // chunk_n)
                slice_dur = part_dur / n_chunks
                for ci in range(n_chunks):
                    chunk = " ".join(words[ci * chunk_n : (ci + 1) * chunk_n])
                    if not chunk:
                        continue
                    c_start = cursor + ci * slice_dur
                    c_end = cursor + min(part_dur, (ci + 1) * slice_dur)
                    caption_cues.append({
                        "start": c_start,
                        "end": c_end,
                        "text": chunk,
                    })
            cursor += part_dur

        if not part_files:
            raise RuntimeError("No highlight parts produced")

        if len(part_files) == 1:
            shutil.copy2(part_files[0], output)
        else:
            list_file = work_dir / "concat.txt"
            list_file.write_text(
                "\n".join(f"file '{p.resolve()}'" for p in part_files), encoding="utf-8"
            )
            # Re-encode concat: stream-copy concat corrupts when parts
            # carry faststart moov atoms (verified 2026-12-15).
            cmd = [
                self.ffmpeg, "-y", "-f", "concat", "-safe", "0",
                "-i", str(list_file),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
                "-movflags", "+faststart", str(output),
            ]
            try:
                await self._run(cmd)
            except Exception:
                cmd = [
                    self.ffmpeg, "-y", "-f", "concat", "-safe", "0",
                    "-i", str(list_file),
                    "-c:v", "libx264", "-c:a", "aac", str(output),
                ]
                await self._run(cmd)

        return caption_cues

    @staticmethod
    def _srt_timestamp(seconds: float) -> str:
        if seconds < 0:
            seconds = 0.0
        ms = int(round(seconds * 1000))
        h, rem = divmod(ms, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, ms = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


    async def export_individual_clips(self, source, highlights, job_id, work_dir, meta):
        """Cut each highlight into its own captioned vertical clip, ranked by score."""
        ranked = sorted(highlights, key=lambda h: float(h.get("score") or 0), reverse=True)
        clips = []
        for i, h in enumerate(ranked, 1):
            raw = work_dir / f"clip_{i:02d}_raw.mp4"
            cues = await self.cut_and_concat(source, [h], raw, work_dir / f"clip{i}")
            captioned = work_dir / f"clip_{i:02d}_captioned.mp4"
            srt = work_dir / f"clip_{i:02d}.srt"
            await self.write_srt(cues, srt)
            hook = (h.get("title") or meta.get("title") or "") if i == 1 else h.get("title")
            await self.burn_captions(raw, srt, captioned, cues=cues, hook_text=hook)
            out = settings.OUTPUT_DIR / f"{job_id}_clip{i}.mp4"
            await self._export_portable(captioned, out, width=1080, height=1920,
                                        label=f"clip{i}")
            thumb = out.with_suffix(".jpg")
            await self._thumbnail(out, thumb)
            clips.append({
                "rank": i,
                "file": str(out),
                "thumbnail": str(thumb),
                "start": h.get("start"), "end": h.get("end"),
                "score": h.get("score"),
                "text": (h.get("text") or "")[:500],
                "duration": await self.probe_duration(out),
            })
            logger.info(f"Clip {i}/{len(ranked)} -> {out.name}")
        return clips

    async def export_social_pack(
        self,
        source: Path,
        primary_out: Path,
        work_dir: Path,
    ) -> Dict[str, str]:
        """
        Portable social masters:
          - vertical 1080x1920 (TikTok / IG Reels / FB Reels) → primary_out
          - square 1080x1080 (IG feed)
        H.264 + AAC + yuv420p + faststart for platform compatibility.
        """
        vertical = primary_out
        square = work_dir / "social_square.mp4"
        square_pub = primary_out.with_name(primary_out.stem + "_square.mp4")

        await self._export_portable(
            source, vertical, width=1080, height=1920, label="vertical"
        )
        try:
            await self._export_portable(
                source, square, width=1080, height=1080, label="square"
            )
            shutil.copy2(square, square_pub)
        except Exception as e:
            logger.warning(f"Square export failed: {e}")
            square_pub = vertical

        return {
            "vertical": str(vertical),
            "square": str(square_pub),
        }

    async def _export_portable(
        self,
        source: Path,
        output: Path,
        width: int,
        height: int,
        label: str = "social",
    ):
        """
        Scale+center-crop to WxH with size-optimized social encode:
        CRF + capped maxrate, medium preset, AAC 96k, faststart.
        """
        crf = str(getattr(settings, "SOCIAL_CRF", 23))
        preset = getattr(settings, "SOCIAL_PRESET", "medium")
        audio_br = getattr(settings, "SOCIAL_AUDIO_BITRATE", "96k")
        maxrate = getattr(settings, "SOCIAL_MAXRATE", "6M")
        bufsize = getattr(settings, "SOCIAL_BUFSIZE", "12M")
        profile = getattr(settings, "SOCIAL_PROFILE", "high")
        level = getattr(settings, "SOCIAL_LEVEL", "4.1")

        crop_x = await self._face_crop_x(source, width, height)
        from services import house_style
        # Fookin HD: lanczos upscale + mild unsharp (sharpens, cannot invent detail)
        vf = house_style.scale_filter(width, height, crop_x=str(crop_x))
        cmd = [
            self.ffmpeg, "-y",
            "-i", str(source),
            "-vf", vf,
            "-c:v", "libx264",
            "-profile:v", profile,
            "-level", level,
            "-preset", preset,
            "-crf", crf,
            "-maxrate", maxrate,
            "-bufsize", bufsize,
            "-pix_fmt", "yuv420p",
            "-x264-params", "aq-mode=3:ref=4:bframes=3:me=hex:subme=6",
            "-c:a", "aac",
            "-b:a", audio_br,
            "-ac", "2",
            "-ar", "44100",
            "-movflags", "+faststart",
            "-max_muxing_queue_size", "9999",
            str(output),
        ]
        await self._run(cmd)
        size_mb = output.stat().st_size / (1024 * 1024)
        logger.info(
            f"Social {label} {width}x{height} CRF={crf} preset={preset} "
            f"→ {output.name} ({size_mb:.1f} MB)"
        )

    async def write_srt(self, cues: List[Dict[str, Any]], srt_path: Path):
        lines = []
        idx = 1
        for c in cues:
            text = (c.get("text") or "").strip()
            if not text:
                continue
            start = float(c["start"])
            end = max(start + 0.4, float(c["end"]))
            lines.append(str(idx))
            lines.append(f"{self._srt_timestamp(start)} --> {self._srt_timestamp(end)}")
            # max ~42 chars per line
            words = text.split()
            row = []
            rows = []
            for w in words:
                trial = (" ".join(row + [w])).strip()
                if len(trial) > 42 and row:
                    rows.append(" ".join(row))
                    row = [w]
                else:
                    row.append(w)
            if row:
                rows.append(" ".join(row))
            lines.append("\n".join(rows[:3]))
            lines.append("")
            idx += 1
        srt_path.write_text("\n".join(lines), encoding="utf-8")
        logger.info(f"Wrote {idx - 1} caption cues → {srt_path.name}")

    async def _face_crop_x(self, source: Path, width: int, height: int) -> str:
        """Crop x-offset (ffmpeg expression or px) centered on a detected face.

        Uses OpenCV Haar cascade when installed; otherwise center crop.
        Samples a mid frame, finds the largest face, maps its center into
        the scaled frame coordinates.
        """
        center = "(in_w-out_w)/2"
        try:
            import cv2  # optional
        except Exception:
            return center
        try:
            frame = source.with_suffix(".face.jpg")
            dur = await self.probe_duration(source)
            await self._run([self.ffmpeg, "-y", "-ss", str(max(0.5, dur / 2)),
                             "-i", str(source), "-frames:v", "1", str(frame)])
            img = cv2.imread(str(frame))
            if img is None:
                return center
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
            if len(faces) == 0:
                return center
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            face_cx_ratio = (x + w / 2) / img.shape[1]
            # scaled width after force_original_aspect_ratio=increase
            scale = max(width / img.shape[1], height / img.shape[0])
            scaled_w = img.shape[1] * scale
            offset = int(max(0, min(scaled_w - width, face_cx_ratio * scaled_w - width / 2)))
            logger.info(f"Face crop offset {offset}px (face at {face_cx_ratio:.2f})")
            return str(offset)
        except Exception as e:
            logger.warning(f"Face crop failed ({e}); center crop")
            return center

    @staticmethod
    def _ass_timestamp(seconds: float) -> str:
        h = int(seconds // 3600); m = int(seconds % 3600 // 60); sec = seconds % 60
        return f"{h}:{m:02d}:{sec:05.2f}"

    async def write_ass_karaoke(self, cues, ass_path: Path, hook_text=None):
        """Word-by-word highlighted captions (Opus-style), timed across each cue."""
        highlight = {
            "hormozi": "&H0000FFFF", "beast": "&H0000FF00",
            "clean": "&H00FFFFFF", "neon": "&H00FFFF00",
        }.get(str(getattr(settings, "CAPTION_STYLE", "hormozi")).lower(), "&H0000FFFF")
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,DejaVu Sans,72,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,6,0,8,60,60,180,1
Style: Karaoke,DejaVu Sans,64,{highlight},&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        lines = [header]
        if hook_text:
            hook = str(hook_text).replace("{", "").replace("}", "").strip()[:90]
            if hook:
                lines.append(
                    f"Dialogue: 1,{self._ass_timestamp(0)},{self._ass_timestamp(3.5)},Hook,,0,0,0,,{hook}")
        for c in cues:
            text = (c.get("text") or "").strip()
            if not text:
                continue
            start, end = float(c["start"]), max(float(c["start"]) + 0.4, float(c["end"]))
            words = text.split()
            # chunk into <=4-word lines for shorts readability
            chunks = [words[i:i+4] for i in range(0, len(words), 4)]
            chunk_dur = (end - start) / max(len(chunks), 1)
            for ci, chunk in enumerate(chunks):
                cs, ce = start + ci * chunk_dur, start + (ci + 1) * chunk_dur
                per = int(chunk_dur * 100 / max(len(chunk), 1))
                body = " ".join(f"{{\k{per}}}{w}" for w in chunk)
                lines.append(
                    f"Dialogue: 0,{self._ass_timestamp(cs)},{self._ass_timestamp(ce)},Karaoke,,0,0,0,,{body}")
        ass_path.write_text("\n".join(lines), encoding="utf-8")
        return ass_path

    async def burn_captions(self, video: Path, srt_path: Path, output: Path, cues=None, hook_text=None):
        """Burn SRT captions into the video (bottom-center, readable)."""
        if not srt_path.exists() or srt_path.stat().st_size < 10:
            shutil.copy2(video, output)
            return

        # Escape path for ffmpeg subtitles filter (windows/linux)
        sub_path = srt_path
        if cues:
            try:
                sub_path = await self.write_ass_karaoke(cues, srt_path.with_suffix(".ass"), hook_text=hook_text)
            except Exception as e:
                logger.warning(f"Karaoke ASS failed ({e}); using SRT")
        srt_escaped = str(sub_path.resolve()).replace("\\", "/").replace(":", "\\:")
        # force_style for high-contrast shorts captions
        style = (
            "Fontname=DejaVu Sans,Fontsize=22,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=3,Outline=2,Shadow=0,"
            "Alignment=2,MarginV=40,Bold=1"
        )
        vf = f"subtitles='{srt_escaped}':force_style='{style}'"
        cmd = [
            self.ffmpeg, "-y",
            "-i", str(video),
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", str(getattr(settings, "INTERMEDIATE_PRESET", "veryfast")),
            "-crf", str(getattr(settings, "INTERMEDIATE_CRF", 23)),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart",
            str(output),
        ]
        try:
            await self._run(cmd)
            logger.info(f"Burned captions → {output.name}")
        except Exception as e:
            logger.warning(f"Subtitle burn failed ({e}); trying drawtext-free copy")
            # Fallback: copy without captions rather than fail the job
            shutil.copy2(video, output)

    async def mux_optional_vo(self, video: Path, vo: Path, output: Path):
        """Mix Polly line under/over the first ~3s as a soft intro bed."""
        cmd = [
            self.ffmpeg,
            "-y",
            "-i",
            str(video),
            "-i",
            str(vo),
            "-filter_complex",
            "[1:a]volume=0.9,adelay=200|200[vo];[0:a][vo]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
            str(output),
        ]
        try:
            await self._run(cmd)
        except Exception as e:
            logger.warning(f"VO mux failed, copying video only: {e}")
            shutil.copy2(video, output)

    # ── metadata package ──────────────────────────────────────────
    async def generate_package(
        self,
        transcript_text: str,
        highlights: List[Dict[str, Any]],
        niche: Optional[str],
        title_hint: Optional[str],
    ) -> Dict[str, Any]:
        hl_text = " | ".join(
            (h.get("text") or h.get("reason") or f"{h['start']:.1f}-{h['end']:.1f}")
            for h in highlights
        )
        system = (
            "You write viral short-form video packaging. Return STRICT JSON with keys: "
            "title (max 80 chars), description (max 300 chars), hashtags (array of 5-12 "
            "strings without #), voiceover_line (one short spoken intro under 18 words or empty)."
        )
        user = (
            f"Niche: {niche or 'general'}\n"
            f"Title hint: {title_hint or ''}\n"
            f"Highlight notes: {hl_text}\n"
            f"Transcript excerpt: {transcript_text[:2500]}\n"
        )
        out: List[Dict[str, Any]] = []
        try:
            raw = await llm_service.generate(user, system=system)
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            data = json.loads(cleaned)
            tags = data.get("hashtags") or []
            tags = [re.sub(r"^#", "", str(t)).strip() for t in tags if str(t).strip()]
            return {
                "title": (data.get("title") or title_hint or "Highlight Clip")[:120],
                "description": (data.get("description") or "")[:500],
                "hashtags": tags[:15],
                "voiceover_line": (data.get("voiceover_line") or "").strip(),
            }
        except Exception as e:
            logger.warning(f"package generation failed: {e}")
            return {
                "title": title_hint or "Highlight Clip",
                "description": (transcript_text or "")[:280],
                "hashtags": [x for x in ["highlights", "fyp", "viral", niche or "video"] if x],
                "voiceover_line": "",
            }


clipping_service = ClippingService()
