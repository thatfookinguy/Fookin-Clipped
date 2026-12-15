"""
Fookin Clipped Persistent Database Layer
SQLite + SQLAlchemy async for job persistence and status tracking.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean, JSON, Enum as SAEnum
)
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy import select, update, delete, func
import enum

from config.settings import settings
from models.schemas import JobStatus, JobPriority

Base = declarative_base()


class JobRecord(Base):
    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True)
    title = Column(String(512), nullable=False)
    prompt = Column(Text, nullable=False)
    status = Column(String(32), default=JobStatus.PENDING.value, index=True)
    priority = Column(Integer, default=JobPriority.NORMAL.value, index=True)
    progress = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    # Artifacts
    script_json = Column(JSON, nullable=True)
    voiceover_path = Column(String(1024), nullable=True)
    video_path = Column(String(1024), nullable=True)
    thumbnail_path = Column(String(1024), nullable=True)
    working_dir = Column(String(1024), nullable=True)

    # Config
    resolution = Column(String(32), default="1920x1080")
    fps = Column(Integer, default=30)
    voice = Column(String(128), nullable=True)
    enable_ai_video = Column(Boolean, default=False)
    style = Column(String(256), default="cinematic")
    max_scenes = Column(Integer, default=8)
    target_duration = Column(Float, nullable=True)

    metadata_json = Column(JSON, default=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "prompt": self.prompt,
            "status": self.status,
            "priority": self.priority,
            "progress": self.progress,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error_message": self.error_message,
            "retry_count": self.retry_count,
            "script": self.script_json,
            "voiceover_path": self.voiceover_path,
            "video_path": self.video_path,
            "thumbnail_path": self.thumbnail_path,
            "working_dir": self.working_dir,
            "resolution": self.resolution,
            "fps": self.fps,
            "voice": self.voice,
            "enable_ai_video": self.enable_ai_video,
            "style": self.style,
            "max_scenes": self.max_scenes,
            "target_duration": self.target_duration,
            "metadata": self.metadata_json or {},
        }


# Engine & Session
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db():
    """Create all tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


# ──────────────────────────────────────────────
# Repository Functions
# ──────────────────────────────────────────────

async def create_job(job_data: Dict[str, Any]) -> JobRecord:
    async with AsyncSessionLocal() as session:
        record = JobRecord(**job_data)
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return record


async def get_job(job_id: str) -> Optional[JobRecord]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JobRecord).where(JobRecord.id == job_id)
        )
        return result.scalar_one_or_none()


async def update_job(job_id: str, updates: Dict[str, Any]) -> Optional[JobRecord]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JobRecord).where(JobRecord.id == job_id)
        )
        record = result.scalar_one_or_none()
        if not record:
            return None
        for key, value in updates.items():
            if hasattr(record, key):
                setattr(record, key, value)
        await session.commit()
        await session.refresh(record)
        return record


async def list_jobs(
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[JobRecord]:
    async with AsyncSessionLocal() as session:
        query = select(JobRecord).order_by(
            JobRecord.priority.desc(),
            JobRecord.created_at.asc()
        )
        if status:
            query = query.where(JobRecord.status == status)
        query = query.limit(limit).offset(offset)
        result = await session.execute(query)
        return list(result.scalars().all())


async def get_next_pending_job() -> Optional[JobRecord]:
    """Fetch highest priority pending/queued job."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JobRecord)
            .where(JobRecord.status == JobStatus.PENDING.value)  # queued = already claimed; re-claiming corrupted outputs
            .order_by(JobRecord.priority.desc(), JobRecord.created_at.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()


async def count_jobs_by_status() -> Dict[str, int]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JobRecord.status, func.count(JobRecord.id))
            .group_by(JobRecord.status)
        )
        return {row[0]: row[1] for row in result.all()}


async def delete_job(job_id: str) -> bool:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            delete(JobRecord).where(JobRecord.id == job_id)
        )
        await session.commit()
        return result.rowcount > 0


class SocialAccount(Base):
    """Connected social publishing account (tokens stored server-side)."""
    __tablename__ = "social_accounts"

    id = Column(String(36), primary_key=True)
    platform = Column(String(32), nullable=False, index=True)  # facebook|instagram|tiktok
    label = Column(String(256), default="")
    external_id = Column(String(128), nullable=True)  # page id / ig user id / open_id
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)
    meta_json = Column(JSON, default=dict)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class PublishRecord(Base):
    """A publish attempt for a completed clip/production job."""
    __tablename__ = "publish_records"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), nullable=False, index=True)
    account_id = Column(String(36), nullable=False, index=True)
    platform = Column(String(32), nullable=False)
    status = Column(String(32), default="pending", index=True)
    # pending | approved | publishing | published | failed | rejected
    caption = Column(Text, nullable=True)
    video_path = Column(String(1024), nullable=True)
    external_post_id = Column(String(256), nullable=True)
    external_url = Column(String(1024), nullable=True)
    error_message = Column(Text, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    meta_json = Column(JSON, default=dict)


async def upsert_social_account(data: Dict[str, Any]) -> SocialAccount:
    async with AsyncSessionLocal() as session:
        acct_id = data.get("id")
        record = None
        if acct_id:
            result = await session.execute(
                select(SocialAccount).where(SocialAccount.id == acct_id)
            )
            record = result.scalar_one_or_none()
        if record is None:
            record = SocialAccount(**data)
            session.add(record)
        else:
            for k, v in data.items():
                if hasattr(record, k) and k != "id":
                    setattr(record, k, v)
            record.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(record)
        return record


async def list_social_accounts(platform: Optional[str] = None) -> List[SocialAccount]:
    async with AsyncSessionLocal() as session:
        q = select(SocialAccount).where(SocialAccount.enabled == True)  # noqa: E712
        if platform:
            q = q.where(SocialAccount.platform == platform)
        result = await session.execute(q.order_by(SocialAccount.created_at.desc()))
        return list(result.scalars().all())


async def get_social_account(account_id: str) -> Optional[SocialAccount]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(SocialAccount).where(SocialAccount.id == account_id)
        )
        return result.scalar_one_or_none()


async def create_publish_record(data: Dict[str, Any]) -> PublishRecord:
    async with AsyncSessionLocal() as session:
        record = PublishRecord(**data)
        session.add(record)
        await session.commit()
        await session.refresh(record)
        return record


async def get_publish_record(pub_id: str) -> Optional[PublishRecord]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(PublishRecord).where(PublishRecord.id == pub_id)
        )
        return result.scalar_one_or_none()


async def update_publish_record(pub_id: str, updates: Dict[str, Any]) -> Optional[PublishRecord]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(PublishRecord).where(PublishRecord.id == pub_id)
        )
        record = result.scalar_one_or_none()
        if not record:
            return None
        for k, v in updates.items():
            if hasattr(record, k):
                setattr(record, k, v)
        await session.commit()
        await session.refresh(record)
        return record


async def list_publish_records(job_id: Optional[str] = None, limit: int = 50) -> List[PublishRecord]:
    async with AsyncSessionLocal() as session:
        q = select(PublishRecord).order_by(PublishRecord.created_at.desc()).limit(limit)
        if job_id:
            q = q.where(PublishRecord.job_id == job_id)
        result = await session.execute(q)
        return list(result.scalars().all())

