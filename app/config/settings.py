"""
Fookin Clipped Configuration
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
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'fookin-clipped.db'}"

    # === Queue & Worker ===
    MAX_CONCURRENT_JOBS: int = 2
    WORKER_POLL_INTERVAL: float = 3.0
    JOB_TIMEOUT_SECONDS: int = 3600
    RETRY_ATTEMPTS: int = 3

    # === Language model ===
    # ollama | openrouter (openrouter adapter planned)
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_TIMEOUT: int = 120
    OLLAMA_TEMPERATURE: float = 0.7
    OLLAMA_MAX_TOKENS: int = 4096
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "meta-llama/llama-3.2-3b-instruct"
    # Operator agent: strong tool-calling model (OpenRouter slug, env-tunable)
    OPERATOR_MODEL: str = "anthropic/claude-sonnet-4.5"
    OPERATOR_FALLBACK_MODEL: str = "openai/gpt-5"
    OPERATOR_MAX_STEPS: int = 4
    OPERATOR_MAX_TOKENS: int = 4096

    # === Postiz publishing (separate service, AGPL — API only) ===
    # Cloud: https://api.postiz.com ; self-hosted: https://your-postiz-host
    POSTIZ_API_URL: str = ""
    POSTIZ_API_KEY: str = ""

    # === ClipsAI (optional MIT clip-finder; heavy deps, off by default) ===
    CLIPSAI_ENABLED: bool = False
    # Modal GPU transcription (see modal_worker.py); empty = local CPU whisper
    MODAL_TRANSCRIBE_URL: str = ""
    # Modal proxy-auth token for the worker endpoint (env only, never chat)
    MODAL_PROXY_KEY: str = ""
    MODAL_PROXY_SECRET: str = ""
    # Caption style preset: hormozi (yellow) | beast (green) | clean (white) | neon (cyan)
    CAPTION_STYLE: str = "hormozi"
    # Encrypts users' bring-your-own API keys at rest (Fernet). Env only.
    VAULT_ENCRYPTION_KEY: str = ""
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    # Owner/admin account seeded from env only (never hardcode, never chat)
    OWNER_EMAIL: str = ""
    OWNER_PASSWORD: str = ""
    OWNER_RESET_PASSWORD: bool = False
    # When true, clip creation requires a logged-in account (plan limits enforced).
    # Default false until desk login UI is wired; logged-in users are always counted.
    REQUIRE_AUTH_FOR_CLIPS: bool = False
    HUGGINGFACE_TOKEN: str = ""  # only for ClipsAI speaker reframing

    # === Voiceover ===
    # auto | polly | windows | edge | pyttsx3
    VOICE_ENGINE: str = "edge"
    DEFAULT_VOICE: str = "Joanna"
    VOICE_RATE: str = "+0%"
    VOICE_VOLUME: str = "+0%"
    AUDIO_SAMPLE_RATE: int = 44100
    AUDIO_CHANNELS: int = 2
    AWS_REGION: str = "us-east-1"
    # Prefer EC2 instance role; static keys optional for local/dev
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    POLLY_ENGINE: str = "neural"
    POLLY_OUTPUT_FORMAT: str = "mp3"

    # === FFmpeg / Rendering ===
    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    DEFAULT_RESOLUTION: str = "1080x1920"  # Fookin HD vertical default
    DEFAULT_FPS: int = 30
    DEFAULT_VIDEO_BITRATE: str = "12M"
    DEFAULT_AUDIO_BITRATE: str = "192k"
    DEFAULT_CODEC: str = "libx264"
    DEFAULT_AUDIO_CODEC: str = "aac"
    PRESET: str = "medium"
    # Social / portable export compression
    SOCIAL_CRF: int = 18                 # 20=larger/higher quality, 23=balanced, 26=smaller
    SOCIAL_PRESET: str = "medium"        # ultrafast|fast|medium|slow
    SOCIAL_AUDIO_BITRATE: str = "192k"
    SOCIAL_MAXRATE: str = "12M"           # peak video bitrate cap
    SOCIAL_BUFSIZE: str = "24M"
    SOCIAL_PROFILE: str = "high"
    SOCIAL_LEVEL: str = "4.2"
    # Intermediate cuts (speed over size)
    INTERMEDIATE_CRF: int = 23
    INTERMEDIATE_PRESET: str = "veryfast"

    # === MuAPI (optional unified image/video provider) ===
    # Key in server .env only. Model names are MuAPI catalog endpoints.
    MUAPI_API_KEY: str = ""
    MUAPI_BASE_URL: str = "https://api.muapi.ai/api/v1"
    MUAPI_IMAGE_MODEL: str = "flux-schnell-image"
    MUAPI_VIDEO_MODEL: str = "kling-4.0-text-to-video"
    MUAPI_POLL_INTERVAL_SECONDS: float = 5.0
    MUAPI_POLL_TIMEOUT_SECONDS: float = 900.0
    # Paid generation: login required by default so anonymous traffic
    # cannot spend the MuAPI balance. Owner/admin always unlimited.
    MUAPI_ALLOW_ANONYMOUS: bool = False

    # === Image generation ===
    # none | openai | stability | replicate | muapi | local
    IMAGE_PROVIDER: str = "none"
    IMAGE_API_KEY: Optional[str] = None
    IMAGE_BASE_URL: Optional[str] = None
    IMAGE_MODEL: str = "dall-e-3"
    IMAGE_SIZE: str = "1024x1792"  # vertical HD default
    ENABLE_IMAGE_GEN: bool = True

    # === Transcription (clipping) ===
    # local (faster-whisper, no key) | openai (Whisper API) | none
    WHISPER_PROVIDER: str = "local"
    OPENAI_API_KEY: Optional[str] = None  # falls back to IMAGE_API_KEY if unset
    WHISPER_MODEL: str = "whisper-1"
    WHISPER_LANGUAGE: Optional[str] = None  # auto-detect if None
    YT_DLP_PATH: str = "yt-dlp"

    # Visual / frame-aware clipping
    ENABLE_VISUAL_HIGHLIGHTS: bool = True
    SCENE_THRESHOLD: float = 0.35
    AUDIO_PEAK_TOP_K: int = 8
    ENABLE_VISION_RANKING: bool = False
    VISION_MODEL: str = "google/gemini-2.0-flash-001"
    VISION_MAX_FRAMES: int = 6

    # === AI Video generation ===
    # disabled | none | local | muapi | runway | kling | luma
    # Note: Amazon Nova Reel reached end of support 2026-09-30 — do not use as default.
    AI_VIDEO_PROVIDER: str = "disabled"
    AI_VIDEO_API_KEY: Optional[str] = None
    AI_VIDEO_BASE_URL: Optional[str] = None
    ENABLE_AI_VIDEO: bool = False
    # Prompt Enhancer: rewrite generation prompts with pro camera/lighting/
    # motion terms before provider calls. Set false to send prompts raw.
    PROMPT_ENHANCER_ENABLED: bool = True
    # Fookin HD house style: engraved defaults, no prompt writing needed
    HOUSE_QUALITY: str = "hd"            # hd | fast
    HOUSE_ORIENTATION: str = "vertical"  # vertical | landscape | square

    # Legacy Nova settings retained only for compatibility; provider is EOL.
    NOVA_MODEL_ID: str = "amazon.nova-reel-v1:0"
    NOVA_S3_OUTPUT_BUCKET: Optional[str] = None
    NOVA_S3_OUTPUT_PREFIX: str = "nova-outputs/"
    NOVA_DURATION_SECONDS: int = 6
    NOVA_FPS: int = 24
    NOVA_DIMENSION: str = "1280x720"
    NOVA_POLL_INTERVAL: float = 10.0
    NOVA_POLL_TIMEOUT: int = 600

    # === AWS storage (general assets / future providers) ===
    AWS_S3_OUTPUT_BUCKET: Optional[str] = None
    AWS_S3_OUTPUT_PREFIX: str = "fookin-clipped-outputs/"

    # === API Server ===
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8741
    API_RELOAD: bool = False
    CORS_ORIGINS: List[str] = ["*"]

    # === Social publishing ===
    PUBLISH_DRY_RUN: bool = True              # True = do not call remote APIs
    PUBLISH_AUTO_AFTER_APPROVE: bool = True
    # Meta app (Facebook / Instagram)
    META_APP_ID: Optional[str] = None
    META_APP_SECRET: Optional[str] = None
    # TikTok app
    TIKTOK_CLIENT_KEY: Optional[str] = None
    TIKTOK_CLIENT_SECRET: Optional[str] = None
    TIKTOK_PRIVACY_LEVEL: str = "SELF_ONLY"   # SELF_ONLY until app is audited

    # === Logging ===
    LOG_LEVEL: str = "INFO"
    LOG_FILE: Path = BASE_DIR / "logs" / "fookin-clipped.log"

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
