"""
Fookin Clipped Engine Configuration
Central settings for the entire production pipeline.
"""

from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional, List

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # === App ===
    APP_ENV: str = "production"

    # === Core Paths ===
    BASE_DIR: Path = BASE_DIR
    JOBS_DIR: Path = BASE_DIR / "jobs"
    OUTPUT_DIR: Path = BASE_DIR / "output"
    TEMPLATES_DIR: Path = BASE_DIR / "templates"
    SCRIPTS_DIR: Path = BASE_DIR / "scripts"
    LOGS_DIR: Path = BASE_DIR / "logs"
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'marketxyn-engine.db'}"

    # === Queue & Worker ===
    MAX_CONCURRENT_JOBS: int = 2
    WORKER_POLL_INTERVAL: float = 3.0
    JOB_TIMEOUT_SECONDS: int = 3600
    RETRY_ATTEMPTS: int = 3

    # === Language model ===
    # ollama | openrouter  (Bedrock optional later — not required)
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_TIMEOUT: int = 120
    OLLAMA_TEMPERATURE: float = 0.7
    OLLAMA_MAX_TOKENS: int = 4096
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "meta-llama/llama-3.2-3b-instruct"

    # === Voiceover ===
    # auto | polly | windows | edge | pyttsx3
    VOICE_ENGINE: str = "edge"
    DEFAULT_VOICE: str = "en-US-JennyNeural"
    VOICE_RATE: str = "+0%"
    VOICE_VOLUME: str = "+0%"
    AUDIO_SAMPLE_RATE: int = 44100
    AUDIO_CHANNELS: int = 2
    AWS_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    POLLY_ENGINE: str = "neural"
    POLLY_OUTPUT_FORMAT: str = "mp3"

    # === FFmpeg / Rendering ===
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    DEFAULT_RESOLUTION: str = "1920x1080"
    DEFAULT_FPS: int = 30
    DEFAULT_VIDEO_BITRATE: str = "5M"
    DEFAULT_AUDIO_BITRATE: str = "128k"
    DEFAULT_CODEC: str = "libx264"
    DEFAULT_AUDIO_CODEC: str = "aac"
    PRESET: str = "medium"
    SOCIAL_CRF: int = 23
    SOCIAL_PRESET: str = "medium"
    SOCIAL_AUDIO_BITRATE: str = "96k"
    SOCIAL_MAXRATE: str = "6M"
    SOCIAL_BUFSIZE: str = "12M"
    SOCIAL_PROFILE: str = "high"
    SOCIAL_LEVEL: str = "4.1"
    INTERMEDIATE_CRF: int = 23
    INTERMEDIATE_PRESET: str = "veryfast"

    # === Image generation ===
    IMAGE_PROVIDER: str = "openai"
    IMAGE_API_KEY: Optional[str] = None
    IMAGE_BASE_URL: Optional[str] = None
    IMAGE_MODEL: str = "dall-e-3"
    IMAGE_SIZE: str = "1792x1024"
    ENABLE_IMAGE_GEN: bool = True

    # === Transcription (clipping) ===
    WHISPER_PROVIDER: str = "openai"
    OPENAI_API_KEY: Optional[str] = None
    WHISPER_MODEL: str = "whisper-1"
    WHISPER_LANGUAGE: Optional[str] = None
    YT_DLP_PATH: str = "yt-dlp"

    ENABLE_VISUAL_HIGHLIGHTS: bool = True
    SCENE_THRESHOLD: float = 0.35
    AUDIO_PEAK_TOP_K: int = 8
    ENABLE_VISION_RANKING: bool = False
    VISION_MODEL: str = "google/gemini-2.0-flash-001"
    VISION_MAX_FRAMES: int = 6

    ENABLE_PYSCENEDETECT: bool = True
    ENABLE_SILENCE_TRIM: bool = True
    SILENCE_THRESHOLD_DB: float = -32.0
    SILENCE_MIN_DURATION: float = 0.35
    ENABLE_FACE_REFRAME: bool = True
    FACE_REFRAME_SAMPLE_FRAMES: int = 12
    WHISPER_WORD_TIMESTAMPS: bool = True

    # === AI Video generation ===
    AI_VIDEO_PROVIDER: str = "disabled"
    AI_VIDEO_API_KEY: Optional[str] = None
    AI_VIDEO_BASE_URL: Optional[str] = None
    ENABLE_AI_VIDEO: bool = False

    AWS_S3_OUTPUT_BUCKET: Optional[str] = None
    AWS_S3_OUTPUT_PREFIX: str = "marketxyn-engine-outputs/"

    # === API Server ===
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8741
    API_RELOAD: bool = False
    CORS_ORIGINS: List[str] = ["*"]

    PUBLISH_DRY_RUN: bool = True
    PUBLISH_AUTO_AFTER_APPROVE: bool = True
    META_APP_ID: Optional[str] = None
    META_APP_SECRET: Optional[str] = None
    TIKTOK_CLIENT_KEY: Optional[str] = None
    TIKTOK_CLIENT_SECRET: Optional[str] = None
    TIKTOK_PRIVACY_LEVEL: str = "SELF_ONLY"

    LOG_LEVEL: str = "INFO"
    LOG_FILE: Path = BASE_DIR / "logs" / "marketxyn-engine.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

for path in [
    settings.JOBS_DIR,
    settings.OUTPUT_DIR,
    settings.TEMPLATES_DIR,
    settings.SCRIPTS_DIR,
    settings.LOGS_DIR,
]:
    path.mkdir(parents=True, exist_ok=True)
