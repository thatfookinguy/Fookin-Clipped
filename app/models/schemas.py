"""
Fookin Clipped Data Models & Schemas
Pydantic models for jobs, scenes, production status, and API contracts.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from uuid import uuid4


class JobStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    PLANNING = "planning"          # LLM script/scenes
    IMAGE_GEN = "image_gen"        # Per-scene image generation
    VOICEOVER = "voiceover"        # Amazon Polly / neural voice
    AI_VIDEO = "ai_video"          # Optional AI video clips
    RENDERING = "rendering"        # FFmpeg assembling video
    # Clipping pipeline
    INGESTING = "ingesting"        # Download / load source video
    TRANSCRIBING = "transcribing"  # Speech-to-text
    HIGHLIGHTING = "highlighting"  # Score and select moments
    CLIPPING = "clipping"          # Cut + assemble final clip
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class SceneType(str, Enum):
    INTRO = "intro"
    NARRATION = "narration"
    BROLL = "broll"
    TITLE = "title"
    TRANSITION = "transition"
    OUTRO = "outro"
    CUSTOM = "custom"


class JobPriority(int, Enum):
    LOW = 1
    NORMAL = 5
    HIGH = 10
    URGENT = 20


# ──────────────────────────────────────────────
# Scene & Script Models
# ──────────────────────────────────────────────

class Scene(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4())[:8])
    order: int
    type: SceneType = SceneType.NARRATION
    title: str = ""
    narration: str = ""                     # Text for voiceover
    visual_description: str = ""            # Prompt for image/video gen
    duration_seconds: float = 5.0
    background_color: str = "#000000"
    text_overlay: Optional[str] = None
    transition: str = "fade"                # fade | cut | dissolve
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ProductionScript(BaseModel):
    title: str
    description: str = ""
    total_duration: float = 0.0
    scenes: List[Scene] = Field(default_factory=list)
    style_guide: str = "cinematic, clean, professional"
    music_mood: Optional[str] = None
    language: str = "en"
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ──────────────────────────────────────────────
# Job Models
# ──────────────────────────────────────────────

class ClipCreate(BaseModel):
    """Create an AI highlight-clip job from a local path or remote URL."""
    title: Optional[str] = None
    source_url: Optional[str] = None          # YouTube / direct mp4 URL
    source_path: Optional[str] = None         # local file on server
    target_duration_min: float = 15.0
    target_duration_max: float = 30.0
    max_highlights: int = 5
    add_voiceover: bool = False               # Polly intro/outro if True
    voice: Optional[str] = None
    niche: Optional[str] = None               # helps titles/hashtags
    priority: JobPriority = JobPriority.NORMAL
    resolution: str = "1080x1920"             # default vertical for shorts


class JobCreate(BaseModel):
    title: str
    prompt: str                             # High-level idea for Ollama
    priority: JobPriority = JobPriority.NORMAL
    resolution: str = "1920x1080"
    fps: int = 30
    voice: Optional[str] = None
    enable_ai_video: bool = False
    style: str = "cinematic, clean, professional"
    max_scenes: int = 8
    target_duration: Optional[float] = None  # seconds
    metadata: Optional[Dict[str, Any]] = None


class JobUpdate(BaseModel):
    status: Optional[JobStatus] = None
    progress: Optional[float] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class Job(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str
    prompt: str
    status: JobStatus = JobStatus.PENDING
    priority: JobPriority = JobPriority.NORMAL
    progress: float = 0.0                   # 0.0 → 1.0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0

    # Production artifacts
    script: Optional[ProductionScript] = None
    voiceover_path: Optional[str] = None
    video_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    working_dir: Optional[str] = None

    # Config overrides
    resolution: str = "1920x1080"
    fps: int = 30
    voice: Optional[str] = None
    enable_ai_video: bool = False
    style: str = "cinematic"
    max_scenes: int = 8
    target_duration: Optional[float] = None

    metadata: Dict[str, Any] = Field(default_factory=dict)

    def mark_started(self):
        self.started_at = datetime.utcnow()
        self.status = JobStatus.QUEUED

    def mark_progress(self, status: JobStatus, progress: float):
        self.status = status
        self.progress = min(max(progress, 0.0), 1.0)

    def mark_completed(self, video_path: str, thumbnail_path: Optional[str] = None):
        self.status = JobStatus.COMPLETED
        self.progress = 1.0
        self.completed_at = datetime.utcnow()
        self.video_path = video_path
        self.thumbnail_path = thumbnail_path

    def mark_failed(self, error: str):
        self.status = JobStatus.FAILED
        self.error_message = error
        self.completed_at = datetime.utcnow()


# ──────────────────────────────────────────────
# API Response Models
# ──────────────────────────────────────────────

class JobResponse(BaseModel):
    id: str
    title: str
    status: JobStatus
    progress: float
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    error_message: Optional[str]
    video_path: Optional[str]
    thumbnail_path: Optional[str]
    priority: JobPriority
    metadata: Dict[str, Any] = Field(default_factory=dict)


class QueueStatus(BaseModel):
    total_jobs: int
    pending: int
    running: int
    completed: int
    failed: int
    active_workers: int
    queue_depth: int


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0-half"
    ollama_available: bool
    ffmpeg_available: bool
    voice_engine: str
    uptime_seconds: float
