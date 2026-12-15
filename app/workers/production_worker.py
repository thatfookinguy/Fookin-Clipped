"""
Fookin Clipped Background Production Worker
Pulls jobs from the persistent queue and runs the full pipeline.
"""

import asyncio
import shutil
from pathlib import Path
from datetime import datetime
from loguru import logger

from config.settings import settings
from core.queue import production_queue
from models.schemas import JobStatus, Job
from services.ollama_service import ollama_service
from services.voice_service import voice_service
from services.ffmpeg_service import ffmpeg_service
from services.ai_video_foundation import ai_video_provider
from services.image_service import image_service
from services.clipping_service import clipping_service


class ProductionWorker:
    def __init__(self, worker_id: int = 0):
        self.worker_id = worker_id
        self.running = False
        self._task: asyncio.Task = None

    async def start(self):
        if self.running:
            return
        self.running = True
        self._task = asyncio.create_task(self._loop())
        logger.info(f"Worker-{self.worker_id} started")

    async def stop(self):
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info(f"Worker-{self.worker_id} stopped")

    async def _loop(self):
        while self.running:
            try:
                job = await production_queue.claim_next()
                if job is None:
                    await asyncio.sleep(settings.WORKER_POLL_INTERVAL)
                    continue

                try:
                    await asyncio.wait_for(
                        self._process_job(job),
                        timeout=float(settings.JOB_TIMEOUT_SECONDS or 3600),
                    )
                except asyncio.TimeoutError:
                    logger.error(f"[{job.id}] TIMEOUT after {settings.JOB_TIMEOUT_SECONDS}s")
                    await self._handle_failure(job, f"Job timed out after {settings.JOB_TIMEOUT_SECONDS}s")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception(f"Worker-{self.worker_id} loop error: {e}")
                await asyncio.sleep(5)

    async def _process_job(self, job: Job):
        logger.info(f"Worker-{self.worker_id} processing job {job.id}: {job.title}")
        work_dir = settings.JOBS_DIR / job.id
        work_dir.mkdir(parents=True, exist_ok=True)

        try:
            meta = job.metadata or {}
            if meta.get("job_type") == "clip":
                await self._process_clip_job(job, work_dir)
                return

            await production_queue.update_status(
                job.id, JobStatus.PLANNING, progress=0.05,
                working_dir=str(work_dir)
            )

            # ── 1. Script & Scene Planning (Ollama) ──────────────────
            script = await ollama_service.plan_script(
                title=job.title,
                prompt=job.prompt,
                style=job.style,
                max_scenes=job.max_scenes,
                target_duration=job.target_duration,
            )
            await production_queue.update_status(
                job.id, JobStatus.PLANNING, progress=0.22,
                script=script
            )
            logger.info(f"[{job.id}] Script ready: {len(script.scenes)} scenes")

            # ── 2. Image generation (per scene) ──────────────────────
            if settings.ENABLE_IMAGE_GEN and image_service.provider.name != "none":
                await production_queue.update_status(
                    job.id, JobStatus.IMAGE_GEN, progress=0.28
                )
                images_dir = work_dir / "images"
                images_dir.mkdir(exist_ok=True)
                for scene in script.scenes:
                    desc = scene.visual_description or scene.title or job.title
                    img_path = images_dir / f"scene_{scene.order:03d}.png"
                    try:
                        await image_service.generate_scene_image(
                            visual_description=desc,
                            output_path=img_path,
                            style=job.style or script.style_guide,
                        )
                        scene.metadata["image"] = str(img_path)
                    except Exception as e:
                        logger.warning(f"[{job.id}] Image gen failed scene {scene.order}: {e}")
                await production_queue.update_status(
                    job.id, JobStatus.IMAGE_GEN, progress=0.40,
                    script=script,
                )
                logger.info(f"[{job.id}] Scene images generated")

            # ── 3. Voiceover (Amazon Polly / neural) ─────────────────
            await production_queue.update_status(
                job.id, JobStatus.VOICEOVER, progress=0.45
            )

            full_narration = " ".join(
                s.narration.strip() for s in script.scenes if s.narration.strip()
            )
            if not full_narration:
                full_narration = job.title

            voiceover_path = work_dir / "voiceover.mp3"
            await voice_service.synthesize(
                text=full_narration,
                output_path=voiceover_path,
                voice=job.voice,
            )
            await production_queue.update_status(
                job.id, JobStatus.VOICEOVER, progress=0.55,
                voiceover_path=str(voiceover_path)
            )
            logger.info(f"[{job.id}] Voiceover generated ({voice_service.engine})")

            # ── 4. Optional AI Video clips ────────────────────────────
            use_ai_video = bool(settings.ENABLE_AI_VIDEO) and (
                job.enable_ai_video if job.enable_ai_video is not None else True
            ) and ai_video_provider.name not in ("none", "disabled")
            if use_ai_video:
                await production_queue.update_status(
                    job.id, JobStatus.AI_VIDEO, progress=0.58
                )
                ai_clips_dir = work_dir / "ai_clips"
                ai_clips_dir.mkdir(exist_ok=True)
                for scene in script.scenes:
                    if not scene.visual_description:
                        continue
                    clip_path = ai_clips_dir / f"ai_{scene.order:03d}.mp4"
                    try:
                        img = (scene.metadata or {}).get("image")
                        kwargs = dict(
                            scene_visual=scene.visual_description,
                            duration=scene.duration_seconds,
                            output_path=clip_path,
                        )
                        # Nova image-to-video when still exists
                        if img and Path(img).exists():
                            import inspect
                            sig = inspect.signature(ai_video_provider.generate_scene_clip)
                            if "image_path" in sig.parameters:
                                kwargs["image_path"] = Path(img)
                        await ai_video_provider.generate_scene_clip(**kwargs)
                        scene.metadata["ai_clip"] = str(clip_path)
                    except Exception as e:
                        logger.warning(f"[{job.id}] AI clip failed scene {scene.order}: {e}")
                await production_queue.update_status(
                    job.id, JobStatus.AI_VIDEO, progress=0.70,
                    script=script,
                )

            # ── 5. MP4 Rendering (FFmpeg) ────────────────────────────
            await production_queue.update_status(
                job.id, JobStatus.RENDERING, progress=0.75
            )

            final_video = settings.OUTPUT_DIR / f"{job.id}.mp4"
            await ffmpeg_service.render_video(
                script=script,
                voiceover_path=voiceover_path,
                output_path=final_video,
                resolution=job.resolution,
                fps=job.fps,
                work_dir=work_dir / "render",
            )

            thumb = final_video.with_suffix(".jpg")
            await production_queue.update_status(
                job.id, JobStatus.COMPLETED, progress=1.0,
                video_path=str(final_video),
                thumbnail_path=str(thumb) if thumb.exists() else None,
            )
            logger.success(f"[{job.id}] COMPLETED → {final_video}")

        except Exception as e:
            logger.exception(f"[{job.id}] FAILED: {e}")
            await production_queue.update_status(
                job.id, JobStatus.FAILED, error=str(e)
            )


    async def _handle_failure(self, job: Job, error: str):
        await production_queue.update_status(job.id, JobStatus.FAILED, error=error)

    async def _process_clip_job(self, job: Job, work_dir: Path):
        meta = job.metadata or {}
        async def progress_cb(status, p, **extra):
            try:
                st = JobStatus(status)
            except ValueError:
                st = JobStatus.CLIPPING
            await production_queue.update_status(job.id, st, progress=p, working_dir=str(work_dir))
        try:
            result = await clipping_service.process_clip_job(
                job_id=job.id, work_dir=work_dir,
                source_url=meta.get("source_url"), source_path=meta.get("source_path"),
                target_min=float(meta.get("target_duration_min") or 15),
                target_max=float(meta.get("target_duration_max") or 30),
                max_highlights=int(meta.get("max_highlights") or 5),
                add_voiceover=bool(meta.get("add_voiceover")),
                voice=job.voice, niche=meta.get("niche"),
                title_hint=job.title, progress_cb=progress_cb,
            )
            meta = {**meta, "package": result.get("package")}
            await production_queue.update_status(
                job.id, JobStatus.COMPLETED, progress=1.0,
                video_path=result.get("video_path"),
                thumbnail_path=result.get("thumbnail_path"), metadata=meta)
            logger.success(f"[{job.id}] CLIP COMPLETED -> {result.get('video_path')}")
        except Exception as e:
            logger.exception(f"[{job.id}] CLIP FAILED: {e}")
            await production_queue.update_status(job.id, JobStatus.FAILED, error=str(e))


class WorkerPool:
    """Manages multiple background workers."""

    def __init__(self, size: int = None):
        self.size = size or settings.MAX_CONCURRENT_JOBS
        self.workers: list[ProductionWorker] = []

    async def start(self):
        for i in range(self.size):
            w = ProductionWorker(worker_id=i)
            await w.start()
            self.workers.append(w)
        logger.info(f"WorkerPool started with {self.size} workers")

    async def stop(self):
        for w in self.workers:
            await w.stop()
        self.workers.clear()
        logger.info("WorkerPool stopped")


# Global pool
worker_pool = WorkerPool()
