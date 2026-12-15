"""
Fookin Clipped Persistent Production Queue
In-memory priority queue backed by SQLite for durability.
"""

import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from collections import deque
from loguru import logger

from models.schemas import Job, JobStatus, JobPriority, JobCreate
from core.database import (
    create_job, get_job, update_job, get_next_pending_job,
    list_jobs, count_jobs_by_status, init_db
)
from config.settings import settings
import uuid


class ProductionQueue:
    """
    Persistent production queue.
    - SQLite is the source of truth.
    - In-memory structures for fast worker access.
    - Survives restarts.
    """

    def __init__(self):
        self._lock = asyncio.Lock()
        self._active: Dict[str, Job] = {}          # currently processing
        self._initialized = False

    async def initialize(self):
        if self._initialized:
            return
        await init_db()
        self._initialized = True
        logger.info("ProductionQueue initialized (SQLite persistent)")

    async def enqueue(self, job_create: JobCreate) -> Job:
        """Add a new job to the persistent queue."""
        async with self._lock:
            job_id = str(uuid.uuid4())
            now = datetime.utcnow()

            record_data = {
                "id": job_id,
                "title": job_create.title,
                "prompt": job_create.prompt,
                "status": JobStatus.PENDING.value,
                "priority": job_create.priority.value,
                "progress": 0.0,
                "created_at": now,
                "resolution": job_create.resolution,
                "fps": job_create.fps,
                "voice": job_create.voice,
                "enable_ai_video": job_create.enable_ai_video,
                "style": job_create.style,
                "max_scenes": job_create.max_scenes,
                "target_duration": job_create.target_duration,
                "metadata_json": (job_create.metadata or {}),
            }

            record = await create_job(record_data)
            job = self._record_to_job(record)
            logger.info(f"Job enqueued: {job.id} | {job.title} | priority={job.priority}")
            return job

    async def claim_next(self) -> Optional[Job]:
        """Worker claims the next highest-priority job."""
        async with self._lock:
            if len(self._active) >= settings.MAX_CONCURRENT_JOBS:
                return None

            record = await get_next_pending_job()
            if not record:
                return None

            # Mark as queued / started
            await update_job(record.id, {
                "status": JobStatus.QUEUED.value,
                "started_at": datetime.utcnow(),
            })

            job = self._record_to_job(record)
            job.status = JobStatus.QUEUED
            job.started_at = datetime.utcnow()
            self._active[job.id] = job
            logger.info(f"Job claimed: {job.id} | active={len(self._active)}")
            return job

    async def update_status(
        self,
        job_id: str,
        status: JobStatus,
        progress: float = None,
        error: str = None,
        **artifacts
    ):
        """Update job status and optional artifacts."""
        async with self._lock:
            updates: Dict[str, Any] = {"status": status.value}
            if progress is not None:
                updates["progress"] = progress
            if error is not None:
                updates["error_message"] = error
            if status == JobStatus.COMPLETED:
                updates["completed_at"] = datetime.utcnow()
                updates["progress"] = 1.0
            if status == JobStatus.FAILED:
                updates["completed_at"] = datetime.utcnow()

            # Artifact fields
            for key in ["script_json", "voiceover_path", "video_path",
                        "thumbnail_path", "working_dir"]:
                if key in artifacts:
                    updates[key] = artifacts[key]

            # Map script object
            if "script" in artifacts and artifacts["script"] is not None:
                updates["script_json"] = artifacts["script"].model_dump()

            record = await update_job(job_id, updates)

            if job_id in self._active:
                if status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                    del self._active[job_id]
                else:
                    # refresh in-memory
                    self._active[job_id] = self._record_to_job(record)

            logger.debug(f"Job {job_id} → {status.value} ({progress})")

    async def get(self, job_id: str) -> Optional[Job]:
        record = await get_job(job_id)
        if not record:
            return None
        return self._record_to_job(record)

    async def list(self, status: Optional[str] = None, limit: int = 50) -> List[Job]:
        records = await list_jobs(status=status, limit=limit)
        return [self._record_to_job(r) for r in records]

    async def stats(self) -> Dict[str, Any]:
        counts = await count_jobs_by_status()
        return {
            "total_jobs": sum(counts.values()),
            "pending": counts.get(JobStatus.PENDING.value, 0) + counts.get(JobStatus.QUEUED.value, 0),
            "running": len(self._active),
            "completed": counts.get(JobStatus.COMPLETED.value, 0),
            "failed": counts.get(JobStatus.FAILED.value, 0),
            "active_workers": len(self._active),
            "queue_depth": counts.get(JobStatus.PENDING.value, 0),
            "by_status": counts,
        }

    async def cancel(self, job_id: str) -> bool:
        async with self._lock:
            record = await get_job(job_id)
            if not record:
                return False
            if record.status in (JobStatus.COMPLETED.value, JobStatus.FAILED.value):
                return False
            await update_job(job_id, {
                "status": JobStatus.CANCELLED.value,
                "completed_at": datetime.utcnow(),
            })
            if job_id in self._active:
                del self._active[job_id]
            return True

    def _record_to_job(self, record) -> Job:
        from models.schemas import ProductionScript
        script = None
        if record.script_json:
            try:
                script = ProductionScript(**record.script_json)
            except Exception:
                pass

        return Job(
            id=record.id,
            title=record.title,
            prompt=record.prompt,
            status=JobStatus(record.status),
            priority=JobPriority(record.priority),
            progress=record.progress or 0.0,
            created_at=record.created_at,
            started_at=record.started_at,
            completed_at=record.completed_at,
            error_message=record.error_message,
            retry_count=record.retry_count or 0,
            script=script,
            voiceover_path=record.voiceover_path,
            video_path=record.video_path,
            thumbnail_path=record.thumbnail_path,
            working_dir=record.working_dir,
            resolution=record.resolution or "1920x1080",
            fps=record.fps or 30,
            voice=record.voice,
            enable_ai_video=bool(record.enable_ai_video),
            style=record.style or "cinematic",
            max_scenes=record.max_scenes or 8,
            target_duration=record.target_duration,
            metadata=record.metadata_json or {},
        )


# Global singleton
production_queue = ProductionQueue()
