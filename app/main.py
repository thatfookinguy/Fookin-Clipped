"""
Fookin Clipped - AI Video Production Engine
Production entry point: Queue + Worker + Ollama + Voice + FFmpeg
"""

import asyncio
import os
import sys
import time
from pathlib import Path
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from pydantic import BaseModel
from typing import Optional as Opt
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from loguru import logger
import uvicorn

from config.settings import settings
from core.queue import production_queue
from models.schemas import (
    JobCreate, JobResponse, QueueStatus, HealthResponse, JobStatus, ClipCreate, JobPriority
)
from workers.production_worker import worker_pool
from services.ollama_service import ollama_service
from services.ffmpeg_service import ffmpeg_service
from services.voice_service import voice_service
from services.image_service import image_service
from services.llm_service import llm_service
from services.publishing import publishing_service


# ── Logging ──────────────────────────────────────────────────────
logger.remove()
logger.add(
    sys.stderr,
    level=settings.LOG_LEVEL,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
    enqueue=True,
)
_STARTED_AT = time.time()

logger.add(
    settings.LOG_FILE,
    rotation="50 MB",
    retention="14 days",
    compression="gz",
    level="DEBUG",
    enqueue=True,
)


# ── Lifespan ─────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Fookin Clipped starting (production)...")
    logger.info(f"LLM provider={llm_service.provider} model={llm_service.model_name}")
    logger.info(f"Voice={voice_service.engine} images={settings.IMAGE_PROVIDER} ai_video={settings.AI_VIDEO_PROVIDER} enable_ai_video={settings.ENABLE_AI_VIDEO}")
    from core.database import init_db
    import core.accounts  # noqa: F401  (registers user/vault tables)
    await init_db()
    from core.accounts import ensure_owner
    _owner = await ensure_owner()
    if _owner:
        logger.success(f"Owner account ready: {_owner} (admin, unlimited)")
    await production_queue.initialize()
    await worker_pool.start()
    sched_task = asyncio.create_task(publishing_service.scheduler_loop())
    logger.success("Queue + Worker pool online")
    yield
    logger.info("Shutting down...")
    sched_task.cancel()
    await worker_pool.stop()
    logger.info("Fookin Clipped stopped")


app = FastAPI(
    title="Fookin Clipped",
    description="AI Video Production Engine – Persistent Queue + Local LLM + Voice + FFmpeg",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/")
async def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/ready")
async def ready():
    """Kubernetes/systemd readiness: queue initialized and workers running."""
    ffmpeg_ok = await ffmpeg_service.is_available()
    if not ffmpeg_ok:
        raise HTTPException(503, "FFmpeg unavailable")
    return {"status": "ready", "workers": settings.MAX_CONCURRENT_JOBS}


# ── Health ───────────────────────────────────────────────────────
@app.get("/health", response_model=HealthResponse)
async def health():
    ollama_ok = await ollama_service.is_available()
    ffmpeg_ok = await ffmpeg_service.is_available()
    return HealthResponse(
        status="ok",
        ollama_available=ollama_ok,
        ffmpeg_available=ffmpeg_ok,
        voice_engine=voice_service.engine,
        uptime_seconds=round(time.time() - _STARTED_AT, 1),
    )


# ── Jobs ─────────────────────────────────────────────────────────
@app.post("/jobs", response_model=JobResponse, status_code=201)
async def create_job(payload: JobCreate):
    job = await production_queue.enqueue(payload)
    return JobResponse(
        id=job.id,
        title=job.title,
        status=job.status,
        progress=job.progress,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        video_path=job.video_path,
        thumbnail_path=job.thumbnail_path,
        priority=job.priority,
        metadata=job.metadata,
    )


@app.get("/jobs", response_model=list[JobResponse])
async def list_jobs(status: str = None, limit: int = 50):
    jobs = await production_queue.list(status=status, limit=limit)
    return [
        JobResponse(
            id=j.id,
            title=j.title,
            status=j.status,
            progress=j.progress,
            created_at=j.created_at,
            started_at=j.started_at,
            completed_at=j.completed_at,
            error_message=j.error_message,
            video_path=j.video_path,
            thumbnail_path=j.thumbnail_path,
            priority=j.priority,
            metadata=j.metadata,
        )
        for j in jobs
    ]


@app.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    job = await production_queue.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return JobResponse(
        id=job.id,
        title=job.title,
        status=job.status,
        progress=job.progress,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        video_path=job.video_path,
        thumbnail_path=job.thumbnail_path,
        priority=job.priority,
        metadata=job.metadata,
    )


@app.delete("/jobs/{job_id}")
async def cancel_job(job_id: str):
    ok = await production_queue.cancel(job_id)
    if not ok:
        raise HTTPException(404, "Job not found or already finished")
    return {"status": "cancelled", "id": job_id}


@app.get("/queue/status", response_model=QueueStatus)
async def queue_status():
    stats = await production_queue.stats()
    return QueueStatus(**stats)


@app.get("/jobs/{job_id}/video")
async def download_video(job_id: str):
    job = await production_queue.get(job_id)
    if not job or not job.video_path:
        raise HTTPException(404, "Video not ready")
    path = Path(job.video_path)
    if not path.exists():
        raise HTTPException(404, "Video file missing")
    return FileResponse(path, media_type="video/mp4", filename=f"{job.title}.mp4")


# ── CLI Runner ───────────────────────────────────────────────────
def run():
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        # Render (and most PaaS) inject PORT and route to it; API_PORT is
        # the local-dev default when PORT is not set.
        port=int(os.environ.get("PORT", settings.API_PORT)),
        reload=settings.API_RELOAD,
        log_level=settings.LOG_LEVEL.lower(),
        workers=1,  # single process: workers managed inside app
        timeout_keep_alive=30,
        limit_concurrency=100,
        access_log=settings.LOG_LEVEL.upper() == "DEBUG",
    )




# ── Clipping ───────────────────────────────────────────────────
async def _clip_gate(authorization: str):
    """Enforce plan clip limits for logged-in users; owner/admin unlimited.

    Anonymous requests pass only while REQUIRE_AUTH_FOR_CLIPS is false
    (desk login UI not wired yet). Returns user or None.
    """
    from core import accounts as _acct
    token = (authorization or "").replace("Bearer ", "").strip()
    user = await _acct.user_for_token(token) if token else None
    if user is None:
        if settings.REQUIRE_AUTH_FOR_CLIPS:
            raise HTTPException(401, "Log in first")
        return None
    try:
        await _acct.check_and_count_clip(user)
    except ValueError as e:
        raise HTTPException(402, str(e))
    return user


@app.post("/clips", response_model=JobResponse, status_code=201)
async def create_clip(payload: ClipCreate, authorization: str = Header(default="")):
    """Ingest a video (URL or server path), extract highlights, export 15–30s clip + package."""
    if not payload.source_url and not payload.source_path:
        raise HTTPException(400, "source_url or source_path is required")
    _user = await _clip_gate(authorization)
    title = payload.title or "Highlight Clip"
    meta = {
        "job_type": "clip",
        "source_url": payload.source_url,
        "source_path": payload.source_path,
        "target_duration_min": payload.target_duration_min,
        "target_duration_max": payload.target_duration_max,
        "max_highlights": payload.max_highlights,
        "add_voiceover": payload.add_voiceover,
        "niche": payload.niche,
    }
    job_payload = JobCreate(
        title=title,
        prompt=f"clip:{payload.source_url or payload.source_path}",
        priority=(JobPriority.HIGH if _user and (_user.is_admin or _user.plan == 'pro') and payload.priority == JobPriority.NORMAL else payload.priority),
        resolution=payload.resolution or "1080x1920",
        voice=payload.voice,
        target_duration=payload.target_duration_max,
        metadata=meta,
    )
    job = await production_queue.enqueue(job_payload)
    return JobResponse(
        id=job.id,
        title=job.title,
        status=job.status,
        progress=job.progress,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        video_path=job.video_path,
        thumbnail_path=job.thumbnail_path,
        priority=job.priority,
        metadata=meta,
    )




@app.post("/clips/upload", response_model=JobResponse, status_code=201)
async def create_clip_upload(
    file: UploadFile = File(...),
    title: str = Form(None),
    niche: str = Form(None),
    target_duration_min: float = Form(15.0),
    target_duration_max: float = Form(30.0),
    add_voiceover: bool = Form(False),
    voice: str = Form(None),
    authorization: str = Header(default=""),
):
    """Upload a video file and queue a highlight clip job."""
    uploads = settings.JOBS_DIR / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "video.mp4").suffix or ".mp4"
    dest = uploads / f"{uuid.uuid4().hex}{suffix}"
    content = await file.read()
    if len(content) < 1000:
        raise HTTPException(400, "File too small")
    dest.write_bytes(content)

    payload = ClipCreate(
        title=title or file.filename or "Uploaded clip",
        source_path=str(dest),
        target_duration_min=target_duration_min,
        target_duration_max=target_duration_max,
        add_voiceover=add_voiceover,
        voice=voice,
        niche=niche,
    )
    return await create_clip(payload, authorization)


# ── Coloring Books ──────────────────────────────────────────────
class ColoringBookIn(BaseModel):
    theme: str
    audience: str = "kids"      # kids | adults
    style: str = "cute"         # cute | bold | intricate
    page_count: int = 20        # 10-50
    title: Opt[str] = None


@app.post("/coloring-books", status_code=201)
async def create_coloring_book(body: ColoringBookIn, authorization: str = Header(default="")):
    from services import coloring_book as cb
    theme = (body.theme or "").strip()
    if len(theme) < 2:
        raise HTTPException(400, "theme is required")
    if body.audience not in cb.AUDIENCES:
        raise HTTPException(400, f"audience must be one of {cb.AUDIENCES}")
    if body.style not in cb.STYLES:
        raise HTTPException(400, f"style must be one of {cb.STYLES}")
    if not (10 <= body.page_count <= 50):
        raise HTTPException(400, "page_count must be 10-50")
    from core import accounts as _acct
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""
    user = await _acct.user_for_token(token) if token else None
    if user is None and settings.REQUIRE_AUTH_FOR_CLIPS:
        raise HTTPException(401, "Log in first")
    if user is not None and not user.is_admin:
        limit = cb.BOOK_LIMITS.get(user.plan, 1)
        if cb.count_books_this_month(user.id) >= limit:
            raise HTTPException(402, f"{user.plan.title()} plan limit reached "
                                f"({limit} coloring books/month) — upgrade for more")
    meta = cb.create_book(theme, body.audience, body.style, body.page_count,
                          (body.title or "").strip(), user.id if user else None)
    return cb.public_book(meta)


@app.get("/coloring-books/{book_id}")
async def coloring_book_status(book_id: str):
    from services import coloring_book as cb
    meta = cb.load_book(book_id)
    if not meta:
        raise HTTPException(404, "Coloring book not found")
    return cb.public_book(meta)


@app.get("/coloring-books/{book_id}/pdf")
async def coloring_book_pdf(book_id: str):
    from services import coloring_book as cb
    meta = cb.load_book(book_id)
    if not meta:
        raise HTTPException(404, "Coloring book not found")
    pdf = cb.books_dir() / book_id / "book.pdf"
    if meta.get("status") != "done" or not pdf.exists():
        raise HTTPException(409, f"Book not ready (status: {meta.get('status')})")
    safe = "".join(c if c.isalnum() or c in " -_" else "" for c in meta["title"]).strip() or "coloring-book"
    return FileResponse(pdf, media_type="application/pdf",
                        filename=f"{safe}.pdf")


# ── Prompt Enhancer ─────────────────────────────────────────────
class PromptEnhanceIn(BaseModel):
    idea: str
    kind: str = "video"         # video | image | coloring
    style: str = "fookin_hd"    # fookin_hd (house default) | cinematic | ugc | product | anime | realistic
    provider: str = "generic"   # generic | runway | kling | luma | veo | sora


@app.post("/prompt/enhance")
async def prompt_enhance(body: PromptEnhanceIn):
    from services import prompt_enhancer as pe
    idea = (body.idea or "").strip()
    if len(idea) < 3:
        raise HTTPException(400, "idea is required")
    if body.kind not in pe.KINDS:
        raise HTTPException(400, f"kind must be one of {pe.KINDS}")
    if body.style not in pe.STYLES:
        raise HTTPException(400, f"style must be one of {pe.STYLES}")
    if body.provider not in pe.PROVIDERS:
        raise HTTPException(400, f"provider must be one of {pe.PROVIDERS}")
    return await pe.enhance(idea, body.kind, body.style, body.provider)


@app.get("/house-style")
async def house_style_info():
    """Fookin HD house preset — engraved defaults, read-only."""
    from services import house_style
    return house_style.public()


# ── AI Generation (MuAPI image/video) ───────────────────────────
class GenerateIn(BaseModel):
    prompt: str
    model: Opt[str] = None       # MuAPI catalog endpoint; default from env
    duration: float = 5.0        # video only, seconds
    quality: Opt[str] = None     # hd (default) | fast
    orientation: Opt[str] = None  # vertical (default) | landscape | square
    image_url: Opt[str] = None    # lipsync face image (public URL)
    video_url: Opt[str] = None    # lipsync face video (public URL)
    audio_url: Opt[str] = None    # lipsync audio (public URL)


async def _generate_gate(authorization: str):
    """Paid generation gate: login + plan limits; owner unlimited.

    Each generation counts as one clip against the monthly plan limit.
    Anonymous is refused unless MUAPI_ALLOW_ANONYMOUS=true, so public
    traffic cannot spend the MuAPI balance.
    """
    from core import accounts as _acct
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""
    user = await _acct.user_for_token(token) if token else None
    if user is None:
        if getattr(settings, "MUAPI_ALLOW_ANONYMOUS", False):
            return None
        raise HTTPException(401, "Log in first — AI generation needs an account")
    try:
        await _acct.check_and_count_clip(user)
    except ValueError as e:
        raise HTTPException(402, str(e))
    return user


@app.get("/generate/status")
async def generate_status():
    from services import muapi_service
    return muapi_service.public_status()


async def _create_generation(kind: str, body: GenerateIn, authorization: str):
    from services import muapi_service
    prompt = (body.prompt or "").strip()
    if len(prompt) < 3:
        raise HTTPException(400, "prompt is required")
    if body.quality and body.quality not in ("hd", "fast"):
        raise HTTPException(400, "quality must be hd or fast")
    if body.orientation and body.orientation not in ("vertical", "landscape", "square"):
        raise HTTPException(400, "orientation must be vertical, landscape or square")
    if not muapi_service.configured():
        raise HTTPException(503, "MuAPI is not configured: set MUAPI_API_KEY "
                                 "in the engine .env and restart")
    user = await _generate_gate(authorization)
    try:
        meta = muapi_service.create_job(
            kind, prompt, model=body.model, duration=body.duration,
            quality=body.quality, orientation=body.orientation,
            user_id=user.id if user else None,
            inputs={"image_url": body.image_url,
                    "video_url": body.video_url,
                    "audio_url": body.audio_url} if kind == "lipsync"
            else None)
    except muapi_service.MuAPIError as e:
        raise HTTPException(400, str(e))
    return muapi_service.public_job(meta)


@app.post("/generate/image", status_code=202)
async def generate_image(body: GenerateIn, authorization: str = Header(default="")):
    return await _create_generation("image", body, authorization)


@app.post("/generate/video", status_code=202)
async def generate_video(body: GenerateIn, authorization: str = Header(default="")):
    return await _create_generation("video", body, authorization)


@app.post("/generate/lipsync", status_code=202)
async def generate_lipsync(body: GenerateIn, authorization: str = Header(default="")):
    return await _create_generation("lipsync", body, authorization)


@app.get("/generate/{job_id}")
async def generate_job_status(job_id: str):
    from services import muapi_service
    meta = muapi_service.load_job(job_id)
    if not meta:
        raise HTTPException(404, "Generation job not found")
    return muapi_service.public_job(meta)


@app.get("/generate/{job_id}/file")
async def generate_job_file(job_id: str):
    from services import muapi_service
    meta = muapi_service.load_job(job_id)
    if not meta or meta.get("status") != "done" or not meta.get("file"):
        raise HTTPException(409, "Generation not ready")
    path = muapi_service.jobs_dir() / Path(meta["file"]).name
    if not path.exists():
        raise HTTPException(404, "Generated file missing")
    media = "video/mp4" if meta["kind"] in ("video", "lipsync") else "image/png"
    return FileResponse(path, media_type=media, filename=path.name)


# ── Operator agent (strong model + tools, approval before spend) ──
class OperatorChatIn(BaseModel):
    message: str
    history: list = []

async def _operator_user(authorization: str):
    from core import accounts as _acct
    token = authorization.replace("Bearer ", "").strip()
    user = await _acct.user_for_token(token) if token else None
    if user is None:
        raise HTTPException(401, "Log in first — Operator needs an account")
    return user

def _operator_executors(user):
    """Real tool executors; spend tools run only after approval tap,
    and count against plan limits then (owner unlimited)."""
    async def _count():
        from core import accounts as _acct
        try:
            await _acct.check_and_count_clip(user)
        except ValueError as e:
            raise RuntimeError(str(e))
    async def gen(kind):
        async def run(args, _uid):
            from services import muapi_service
            if not muapi_service.configured():
                raise RuntimeError("MuAPI is not configured: set MUAPI_API_KEY in the engine .env")
            await _count()
            meta = muapi_service.create_job(
                kind, args.get("prompt", ""), model=args.get("model"),
                duration=float(args.get("duration") or 5),
                orientation=args.get("orientation"), user_id=user.id,
                inputs={k: args.get(k) for k in ("image_url", "video_url", "audio_url")}
                if kind == "lipsync" else None)
            return muapi_service.public_job(meta)
        return run
    async def clip(args, _uid):
        await _count()
        payload = ClipCreate(source_url=args.get("source_url"),
                             title=args.get("title"), niche=args.get("niche"))
        job = await production_queue.enqueue(JobCreate(
            title=payload.title or "Highlight Clip",
            prompt=f"clip:{payload.source_url}", resolution="1080x1920",
            metadata={"job_type": "clip", "source_url": payload.source_url,
                      "niche": payload.niche, "via": "operator"}))
        return {"job_id": job.id, "status": job.status}
    async def coloring(args, _uid):
        from services import coloring_book as cb
        if not user.is_admin:
            limit = cb.BOOK_LIMITS.get(user.plan, 1)
            if cb.count_books_this_month(user.id) >= limit:
                raise RuntimeError(f"{user.plan.title()} plan coloring limit reached ({limit}/month)")
        meta = cb.create_book(args.get("theme", ""), args.get("audience") or "kids",
                              args.get("style") or "cute",
                              max(10, min(50, int(args.get("page_count") or 20))),
                              "", user.id)
        return cb.public_book(meta)
    async def enhance(args, _uid):
        from services import prompt_enhancer as pe
        return await pe.enhance(args.get("idea", ""), args.get("kind") or "video",
                                args.get("style") or "fookin_hd", "generic")
    async def schedule(args, _uid):
        return await publishing_service.queue_publish(
            job_id=args.get("job_id"), account_id=args.get("account_id"),
            caption=args.get("caption"), auto_approve=True,
            schedule_at=args.get("schedule_at"))
    return {"generate_image": None, "generate_video": None, "generate_lipsync": None,
            "clip_url": clip, "coloring_book": coloring,
            "enhance_prompt": enhance, "schedule_publish": schedule, "_gen": gen}

async def _operator_executors_ready(user):
    ex = _operator_executors(user)
    gen = ex.pop("_gen")
    for kind in ("image", "video", "lipsync"):
        ex[f"generate_{kind}"] = await gen(kind)
    return ex

@app.get("/operator/status")
async def operator_status():
    from services import operator_agent
    return operator_agent.public_status()

@app.get("/operator/playbooks")
async def operator_playbooks():
    from services import operator_playbooks
    return {"playbooks": operator_playbooks.public_list()}

@app.post("/operator/chat")
async def operator_chat(body: OperatorChatIn, authorization: str = Header(default="")):
    from services import operator_agent
    user = await _operator_user(authorization)
    if len((body.message or "").strip()) < 2:
        raise HTTPException(400, "message is required")
    try:
        return await operator_agent.chat(
            user.id, body.message, history=body.history,
            executors=await _operator_executors_ready(user))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

@app.get("/operator/brand")
async def operator_brand(authorization: str = Header(default="")):
    from services import operator_agent
    user = await _operator_user(authorization)
    return {"brand_memory": operator_agent.get_brand(user.id)}

@app.post("/operator/actions/{action_id}/approve")
async def operator_approve(action_id: str, authorization: str = Header(default="")):
    from services import operator_agent
    user = await _operator_user(authorization)
    rec = operator_agent.get_action(action_id)
    if not rec or str(rec["user_id"]) != str(user.id):
        raise HTTPException(404, "Action not found")
    if rec["status"] != "pending_approval":
        raise HTTPException(409, f"Action already {rec['status']}")
    rec = await operator_agent.execute_action(
        rec, await _operator_executors_ready(user))
    return operator_agent.public_action(rec)

@app.post("/operator/actions/{action_id}/reject")
async def operator_reject(action_id: str, authorization: str = Header(default="")):
    from services import operator_agent
    user = await _operator_user(authorization)
    rec = operator_agent.get_action(action_id)
    if not rec or str(rec["user_id"]) != str(user.id):
        raise HTTPException(404, "Action not found")
    return operator_agent.public_action(operator_agent.reject_action(rec))

# ── Support chat (knowledge-grounded, FAQ fallback) ─────────────
class SupportIn(BaseModel):
    message: str


@app.post("/support/chat")
async def support_chat_endpoint(body: SupportIn):
    from services import support_chat
    try:
        return await support_chat.answer(body.message)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/support/topics")
async def support_topics():
    from services import support_chat
    kb = support_chat.knowledge()
    return {"product": kb["product"], "updated": kb["updated"],
            "topics": [f["question"] for f in kb["faqs"]],
            "support_email": kb["support_email"]}


# ── Accounts + BYOK vault ───────────────────────────────────────
from fastapi import Header
from core import accounts as acct_mod


class AuthIn(BaseModel):
    email: str
    password: str


class VaultIn(BaseModel):
    provider: str
    secret: str
    label: Opt[str] = ""


async def _current_user(authorization: str = Header(default="")):
    token = authorization.replace("Bearer ", "").strip()
    user = await acct_mod.user_for_token(token)
    if not user:
        raise HTTPException(401, "Log in first")
    return user


@app.post("/auth/register")
async def auth_register(body: AuthIn):
    try:
        return await acct_mod.register(body.email, body.password)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/auth/login")
async def auth_login(body: AuthIn):
    try:
        return await acct_mod.login(body.email, body.password)
    except ValueError as e:
        raise HTTPException(401, str(e))


@app.get("/auth/me")
async def auth_me(authorization: str = Header(default="")):
    return acct_mod.public_user(await _current_user(authorization))


@app.post("/vault")
async def vault_add(body: VaultIn, authorization: str = Header(default="")):
    user = await _current_user(authorization)
    try:
        return await acct_mod.vault_put(user, body.provider, body.secret, body.label or "")
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@app.get("/vault")
async def vault_entries(authorization: str = Header(default="")):
    return {"entries": await acct_mod.vault_list(await _current_user(authorization))}


@app.delete("/vault/{entry_id}")
async def vault_remove(entry_id: str, authorization: str = Header(default="")):
    ok = await acct_mod.vault_delete(await _current_user(authorization), entry_id)
    if not ok:
        raise HTTPException(404, "Entry not found")
    return {"ok": True}


@app.get("/postiz/status")
async def postiz_status():
    from services.postiz_service import postiz_service
    if not postiz_service.configured:
        return {"configured": False, "hint": "Set POSTIZ_API_URL + POSTIZ_API_KEY in engine .env"}
    try:
        integrations = await postiz_service.list_integrations()
        return {"configured": True, "channels": [
            {"id": i.get("id"), "name": i.get("name"), "provider": i.get("providerIdentifier")}
            for i in integrations]}
    except Exception as e:
        return {"configured": True, "error": f"{type(e).__name__}: {e}"}


class PostizPublishIn(BaseModel):
    job_id: str
    caption: Opt[str] = None
    integration_ids: Opt[list] = None
    schedule_at: Opt[str] = None  # ISO datetime; omit = draft in Postiz


@app.post("/postiz/publish")
async def postiz_publish(payload: PostizPublishIn):
    """Send a finished clip to Postiz for scheduling across connected channels."""
    from services.postiz_service import PostizNotConfigured, postiz_service
    job = await production_queue.get(payload.job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    meta = job.metadata or {}
    package = meta.get("package") or {}
    clip_file = (package.get("files") or {}).get("vertical") or meta.get("output_path")
    if not clip_file or not Path(clip_file).exists():
        # fall back: newest mp4 in the job dir
        candidates = sorted((settings.JOBS_DIR / payload.job_id).rglob("*.mp4"),
                            key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            raise HTTPException(409, "Clip file not ready yet")
        clip_file = str(candidates[0])
    caption = payload.caption or " ".join(filter(None, [
        package.get("title"), package.get("description"),
        " ".join(package.get("hashtags") or []),
    ])) or "New clip"
    try:
        result = await postiz_service.publish_clip(
            Path(clip_file), caption, payload.integration_ids, payload.schedule_at)
    except PostizNotConfigured as e:
        raise HTTPException(503, str(e))
    except Exception as e:
        raise HTTPException(502, f"Postiz publish failed: {type(e).__name__}: {e}")
    return {"ok": True, "postiz": result}


@app.get("/clips/{job_id}/package")
async def clip_package(job_id: str):
    job = await production_queue.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    meta = job.metadata or {}
    package = meta.get("package")
    if not package:
        # try work dir sidecar
        pkg_path = settings.JOBS_DIR / job_id / "package.json"
        if pkg_path.exists():
            import json
            package = json.loads(pkg_path.read_text())
        else:
            raise HTTPException(404, "Package not ready")
    return package




# ── Social accounts & publishing ────────────────────────────────
from pydantic import BaseModel
from typing import Optional as Opt

class SocialAccountIn(BaseModel):
    platform: str                          # facebook | instagram | tiktok
    access_token: str
    external_id: Opt[str] = None           # Page ID / IG user ID / open_id
    label: Opt[str] = None
    refresh_token: Opt[str] = None


class PublishIn(BaseModel):
    job_id: str
    account_id: str
    caption: Opt[str] = None
    video_path: Opt[str] = None
    auto_approve: bool = False             # skip review desk
    schedule_at: Opt[str] = None           # ISO UTC datetime; omit = now/pending


@app.get("/social/accounts")
async def social_accounts(platform: str = None):
    return {"accounts": await publishing_service.list_accounts(platform)}


@app.post("/social/accounts")
async def social_connect(body: SocialAccountIn):
    """Register a platform token (after OAuth outside Fookin Clipped or manual paste)."""
    try:
        acct = await publishing_service.connect_account(
            platform=body.platform,
            access_token=body.access_token,
            external_id=body.external_id,
            label=body.label,
            refresh_token=body.refresh_token,
        )
        return acct
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/publish")
async def publish_queue(body: PublishIn):
    """Queue a publish for a completed job. Default status=pending (needs approve)."""
    try:
        return await publishing_service.queue_publish(
            job_id=body.job_id,
            account_id=body.account_id,
            caption=body.caption,
            video_path=body.video_path,
            auto_approve=body.auto_approve,
            schedule_at=body.schedule_at,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/publish/{publish_id}/approve")
async def publish_approve(publish_id: str, execute: bool = True):
    """Mark checked/approved and optionally post immediately."""
    try:
        return await publishing_service.approve(publish_id, execute=execute)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/publish/{publish_id}/reject")
async def publish_reject(publish_id: str, reason: str = ""):
    try:
        return await publishing_service.reject(publish_id, reason=reason)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/publish/{publish_id}/execute")
async def publish_execute(publish_id: str):
    """Force execute an approved publish."""
    try:
        return await publishing_service.execute_publish(publish_id)
    except Exception as e:
        raise HTTPException(400, str(e))


class ScheduleIn(BaseModel):
    job_id: str
    account_ids: list
    caption: Opt[str] = None
    schedule_at: Opt[str] = None


@app.post("/schedule")
async def schedule_everywhere(body: ScheduleIn):
    """Schedule one clip across many connected accounts at once."""
    results = []
    for account_id in body.account_ids:
        try:
            results.append(await publishing_service.queue_publish(
                job_id=body.job_id, account_id=account_id,
                caption=body.caption, auto_approve=True,
                schedule_at=body.schedule_at))
        except Exception as e:
            results.append({"account_id": account_id, "error": str(e)})
    return {"scheduled": results}


@app.get("/schedule/calendar")
async def schedule_calendar(limit: int = 100):
    from core.database import list_publish_records
    rows = await list_publish_records(limit=limit)
    items = [publishing_service._pub_public(r) for r in rows]
    items.sort(key=lambda i: i.get("schedule_at") or i.get("created_at") or "")
    return {"items": items}


@app.get("/publish")
async def publish_list(job_id: str = None, limit: int = 50):
    from core.database import list_publish_records
    rows = await list_publish_records(job_id=job_id, limit=limit)
    return {
        "items": [publishing_service._pub_public(r) for r in rows]
    }


@app.get("/publish/{publish_id}")
async def publish_get(publish_id: str):
    from core.database import get_publish_record
    rec = await get_publish_record(publish_id)
    if not rec:
        raise HTTPException(404, "not found")
    return publishing_service._pub_public(rec)


if __name__ == "__main__":
    run()

# ── Studio engine API (/v1) — used by the Fookin Clipped desk ────
class V1ClipIn(BaseModel):
    url: str
    max_clips: Opt[int] = 5
    target_seconds: Opt[float] = 30.0
    platforms: Opt[list] = None
    style: Opt[str] = None

def _v1_job(job) -> dict:
    status_map = {"pending": "queued", "queued": "queued", "completed": "done",
                  "failed": "error", "cancelled": "error"}
    return {"id": job.id, "status": status_map.get(job.status, "running"),
            "progress": job.progress, "error": job.error_message,
            "result": {"video_url": f"/v1/jobs/{job.id}/video"} if job.video_path else None}

@app.post("/v1/clips", status_code=201)
async def v1_create_clip(payload: V1ClipIn, authorization: str = Header(default="")):
    from models.schemas import ClipCreate as _CC
    job = await create_clip(_CC(source_url=payload.url, max_highlights=payload.max_clips or 5,
        target_duration_min=max(5.0, (payload.target_seconds or 30) * 0.5),
        target_duration_max=payload.target_seconds or 30, niche=payload.style), authorization)
    return {"job_id": job.id}

@app.get("/v1/jobs/{job_id}")
async def v1_get_job(job_id: str):
    job = await production_queue.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return _v1_job(job)

@app.get("/v1/jobs")
async def v1_list_jobs():
    return [_v1_job(j) for j in await production_queue.list(limit=50)]

@app.get("/v1/jobs/{job_id}/video")
async def v1_job_video(job_id: str):
    return await download_video(job_id)

@app.post("/v1/affiliate/plan")
async def v1_affiliate_plan(payload: dict):
    # Honest stub: returns a structured plan template; LLM wiring via
    # OPENROUTER_API_KEY is the next step (Operator path in studio).
    name = payload.get("product_name") or "your product"
    return {"plan": {"product": name, "audience": payload.get("audience"),
            "angle": payload.get("angle"),
            "hooks": [f"Stop scrolling — {name} changed my routine",
                      f"I tested {name} for 7 days, here's the truth",
                      f"3 reasons {name} is worth it"],
            "note": "Template plan. Set OPENROUTER_API_KEY for AI-generated plans."}}
