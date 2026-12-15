# Fookin Clipped — Phase 1 Existing System Audit

**Date:** 2026-11-20  
**Scope:** Code inspection only. No runtime integration tests were executed against live Ollama/AWS/OpenAI in this audit.  
**Directive:** Preserve existing architecture; do not rewrite working systems.

---

## 1. Executive summary

Fookin Clipped today is a **single-tenant AI video production engine**:

- Text prompt → script/scenes (Ollama) → images → voice → optional AI video clips → FFmpeg MP4
- Persistent SQLite job queue + in-process background workers
- FastAPI control plane + CLI + Linux/Docker deploy assets
- Next.js **bridge drop-ins** (not a full multi-tenant SaaS app)

It is **not** yet: affiliate marketing, clipping-from-source-video, publishing, analytics/attribution, rights/compliance, multi-tenant SaaS, marketplace, or autonomous campaign orchestration.

Almost all implemented code is **category 2 (implemented, untested in CI)** — there is **no automated test suite**.

---

## 2. Component classification

Legend:  
**1** Implemented + tested · **2** Implemented, untested · **3** Partial · **4** Missing · **5** Blocked by external credentials/infra

### 2.1 Control plane & infrastructure

| Component | Path | Class | Notes |
|-----------|------|-------|--------|
| REST API (FastAPI) | `main.py` | **2** | Jobs CRUD-ish, health, ready, video download |
| Persistent SQLite queue | `core/database.py`, `core/queue.py` | **2** | Single-node; not multi-instance safe |
| Background worker pool | `workers/production_worker.py` | **2** | In-process asyncio workers |
| Job lifecycle / status | `models/schemas.py` + queue updates | **2** | Full status enum wired through worker |
| CLI | `cli.py` | **2** | health, create, list, status, watch, queue |
| Central config / env | `config/settings.py`, `.env.example` | **2** | pydantic-settings |
| Logging (loguru) | `main.py` | **2** | Rotation + retention configured |
| Linux systemd | `deploy/fookin-clipped.service`, `install-linux.sh` | **2** | Scripts present; not verified on target host |
| Docker / Compose | `Dockerfile`, `docker-compose.yml` | **2** | Includes optional Ollama service |
| Preflight checks | `deploy/preflight.sh` | **2** | ffmpeg + dirs + Ollama warn |
| Automated tests | — | **4** | None found |
| Auth / multi-tenant | — | **4** | Missing |
| PostgreSQL / Redis / migrations framework | — | **4** | Missing (SQLite only) |
| Secrets manager | — | **4** | Env vars only |

### 2.2 Generation pipeline

| Component | Path | Class | Notes |
|-----------|------|-------|--------|
| Ollama script/scene planning | `services/ollama_service.py` | **2 / 5** | Code complete; needs running Ollama + model |
| Image gen — OpenAI | `services/image_service.py` | **2 / 5** | HTTP implemented; needs `IMAGE_API_KEY` |
| Image gen — Stability | same | **2 / 5** | Implemented; needs key |
| Image gen — Replicate | same | **2 / 5** | Implemented; needs key |
| Image gen — local placeholder | same | **2** | Pillow gradients; no API |
| Voice — Amazon Polly | `services/voice_service.py` | **2 / 5** | boto3; needs AWS + Polly |
| Voice — edge-tts | same | **2** | Network to Microsoft Edge TTS |
| Voice — Windows SAPI | same | **2** | Windows only |
| Voice — pyttsx3 | same | **2** | Fallback |
| AI video — Nova Reel | `services/ai_video_foundation.py` | **2 / 5** | StartAsyncInvoke + poll + S3 download coded |
| AI video — local placeholder | same | **2** | FFmpeg gradients |
| AI video — Runway / Kling / Luma | same | **3** | Stubs (`NotImplementedError`) |
| FFmpeg assembly + thumbnail | `services/ffmpeg_service.py` | **2 / 5** | Needs ffmpeg binary; Ken Burns + concat + mux |
| Retry on job failure | worker | **3** | `RETRY_ATTEMPTS` in settings unused in worker |
| Job timeout enforcement | worker | **3** | `JOB_TIMEOUT_SECONDS` not enforced in loop |

### 2.3 Frontend / bridge

| Component | Path | Class | Notes |
|-----------|------|-------|--------|
| Next.js page (dashboard) | `bridge/src/app/page.tsx` | **2** | Drop-in for external Next app |
| Projects API route | `bridge/src/app/api/projects/route.ts` | **2** | JSON file store |
| Jobs API bridge | `bridge/src/app/api/jobs/route.ts` | **2** | Proxies to Fookin Clipped or local JSON |
| Project store | `bridge/src/lib/project-store.ts` | **2** | Atomic JSON write |
| Full Next.js app repo | — | **4** | Only bridge files; not a complete app |
| Auth, billing, multi-workspace UI | — | **4** | Missing |

### 2.4 Master-directive domains (Phases 2–11)

| Domain | Class |
|--------|-------|
| Shared AI intelligence layer (multi-model, cost tracking, embeddings, ranking) | **4** |
| AI clipping engine (ingest, ASR, diarization, highlight scoring, reframing, captions) | **4** |
| Affiliate network adapters + product scoring + campaign gen | **4** |
| Publishing (YouTube/TikTok/IG/etc.) | **4** |
| Analytics & revenue attribution | **4** |
| Rights & compliance | **4** |
| Commercial SaaS (Stripe, tenants) | **4** |
| Creator marketplace | **4** |
| Autonomous campaign orchestration | **4** |

---

## 3. Architecture (current)

```
                    ┌─────────────────────────────┐
                    │  Next.js host app (external) │
                    │  bridge: page + /api/*       │
                    └──────────────┬──────────────┘
                                   │ HTTP
                    ┌──────────────▼──────────────┐
                    │  FastAPI main.py :8741       │
                    │  /jobs /health /ready /queue │
                    └──────────────┬──────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
     ┌────────▼────────┐  ┌────────▼────────┐  ┌───────▼────────┐
     │ ProductionQueue │  │  WorkerPool     │  │  FileResponse  │
     │ SQLite fookin-clipped.db│  │  N workers      │  │  output/*.mp4  │
     └────────┬────────┘  └────────┬────────┘  └────────────────┘
              │                    │
              │           ┌────────▼────────────────────────────┐
              │           │ ProductionWorker._process_job       │
              │           │ 1 PLANNING  → Ollama                │
              │           │ 2 IMAGE_GEN → image_service         │
              │           │ 3 VOICEOVER → voice_service         │
              │           │ 4 AI_VIDEO  → ai_video_provider     │
              │           │ 5 RENDERING → ffmpeg_service        │
              │           └─────────────────────────────────────┘
              │
     External services (optional / required by config):
       Ollama | AWS Polly | AWS Bedrock Nova + S3 | OpenAI/Stability/Replicate | FFmpeg
```

**Process model:** Single uvicorn process; workers are asyncio tasks inside that process. SQLite is the durability layer. Horizontal scale-out of multiple API processes against one SQLite file is **not** supported.

---

## 4. API inventory (backend)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness + ollama/ffmpeg/voice engine flags |
| GET | `/ready` | Readiness (requires ffmpeg) |
| POST | `/jobs` | Enqueue production job (`JobCreate`) |
| GET | `/jobs` | List jobs (optional `status`, `limit`) |
| GET | `/jobs/{id}` | Job detail |
| DELETE | `/jobs/{id}` | Cancel if not finished |
| GET | `/queue/status` | Aggregate queue stats |
| GET | `/jobs/{id}/video` | Download completed MP4 |

OpenAPI available at `/docs` when server runs.

### Bridge (Next.js host)

| Method | Path | Purpose |
|--------|------|---------|
| GET/POST/PATCH/DELETE | `/api/projects` | Local JSON project store |
| GET/POST | `/api/jobs` | Queue via Fookin Clipped or local JSON fallback |

Env: `FOOKIN_CLIPPED_URL`, `USE_FOOKIN_CLIPPED`.

---

## 5. Dependency inventory

### Python (requirements.txt)
fastapi, uvicorn, pydantic, pydantic-settings, sqlalchemy, aiosqlite, httpx, python-multipart, aiofiles, python-dotenv, rich, typer, apscheduler, edge-tts, pydub, Pillow, numpy, moviepy, psutil, loguru, orjson, tenacity, watchdog, boto3/botocore, Windows-only pyttsx3/comtypes/pywin32.

### System / external
| Dependency | Used by | Required always? |
|------------|---------|------------------|
| Python 3.11+ | runtime | Yes |
| FFmpeg / ffprobe | render | Yes for video output |
| Ollama + chat model | planning | Yes for real scripts (fallback exists) |
| AWS account + Polly | default voice | If `VOICE_ENGINE=polly` |
| AWS Bedrock Nova + S3 bucket | AI video | If `AI_VIDEO_PROVIDER=nova` |
| OpenAI/Stability/Replicate key | images | If not `IMAGE_PROVIDER=local` |

### Not present but needed for later phases
PostgreSQL, Redis, Stripe SDK, Whisper/ASR stack, social OAuth SDKs, affiliate network SDKs, migration tool (Alembic), auth (JWT/session), object storage abstraction beyond Nova S3.

---

## 6. Data model (current)

Single table conceptually: **jobs** (`JobRecord`)

- Identity: id, title, prompt, status, priority, progress, timestamps, error, retry_count  
- Artifacts: script_json, voiceover_path, video_path, thumbnail_path, working_dir  
- Config: resolution, fps, voice, enable_ai_video, style, max_scenes, target_duration  
- metadata_json  

No tables for: users, tenants, clips, sources, affiliates, publications, analytics, rights, costs.

Bridge stores: `data/projects.json`, `data/jobs.json` (local mirror).

---

## 7. Gaps vs master directive (missing functionality report)

| Directive area | Gap |
|----------------|-----|
| Shared AI intelligence | Only Ollama text + image/video providers; no unified provider interface, cost/token tracking, embeddings, ranking, vision analysis, ASR |
| Clipping engine | No source video ingest, transcription, diarization, highlight scoring, caption burn-in, smart reframe |
| Affiliate | No network adapters, product DB, opportunity scoring, disclosure pipeline |
| Publishing | No social OAuth or upload |
| Analytics / attribution | No metrics store; no ROI calculations |
| Rights / compliance | No rights records or policy gates |
| SaaS | No auth, Stripe, tenant isolation |
| Marketplace | Design-only later |
| Autonomy | No campaign orchestrator |
| Quality | No automated QC suite; no unit/integration tests |
| Scale | SQLite + in-process workers limit multi-node |

---

## 8. Risks & constraints (preserve-first)

1. **Do not replace** the job queue/worker/FFmpeg path — it is the generation core for affiliate video and original content production.  
2. **SQLite is acceptable** for the generation engine node; commercial multi-tenant data should be a **separate** store (PostgreSQL) later.  
3. **Nova / Polly / image APIs** are credential-blocked until AWS and API keys are configured.  
4. **Runway/Kling/Luma** stubs must not be reported as complete.  
5. **Bridge is not the SaaS product** — expanding Next.js is Phase 8; keep bridge compatible meanwhile.  
6. **No tests** → any “done” claim requires adding tests as work proceeds.

---

## 9. Prioritized implementation roadmap

Aligned with directive: **own affiliate + clipping ops first**, then SaaS, then marketplace.

### Wave 0 — Stabilize existing engine (short)
1. Add minimal pytest smoke tests (health, enqueue, fallback script path).  
2. Wire `RETRY_ATTEMPTS` / basic job timeout.  
3. Document credential matrix for Polly / Nova / images.  
4. Optional: cost fields on job metadata (stub counters).

### Wave 1 — Shared AI intelligence (Phase 2 core)
1. `services/intelligence/` provider registry (LLM, vision, ASR, embeddings).  
2. Task-routed model selection + fallbacks.  
3. Structured JSON output + validation/retry.  
4. Token/cost event log (DB table or append-only store).  
5. Keep Ollama as default local LLM adapter.

### Wave 2 — AI clipping engine (Phase 3)
1. Source asset ingest API + storage metadata.  
2. Transcription + word timestamps (Whisper or cloud ASR).  
3. Scene/highlight candidate extraction + scoring model.  
4. Clip cut via FFmpeg (reuse existing ffmpeg service patterns).  
5. Captions, 9:16 reframe, thumbnails, QC checks.  
6. Integrate finished clips as inputs to existing production jobs where useful.

### Wave 3 — Affiliate intelligence (Phase 4)
1. Affiliate provider adapter interface + 1–2 networks first (e.g. Amazon Associates where API permits).  
2. Product opportunity scoring with explicit NO-GO.  
3. Campaign package generation → scripts → existing Fookin Clipped job enqueue.  
4. Disclosure templates + claim checklist (human approval gate).

### Wave 4 — Publishing + analytics (Phases 5–6)
1. OAuth connections table + token refresh.  
2. One platform vertical slice (e.g. YouTube) before multi-platform.  
3. Publish queue separate from generation queue.  
4. Metrics ingestion + content-level ROI views; feedback into scoring.

### Wave 5 — Rights, SaaS, autonomy (Phases 7–8, 11)
1. Rights records gate publishing.  
2. Auth + Stripe + tenant isolation on expanded Next.js.  
3. Orchestrator workflows with automation levels.  
4. Marketplace architecture only after core revenue loop works.

---

## 10. Recommended next action

**Do not start Phase 2+ implementation until you confirm:**

1. AWS region, Polly, Bedrock Nova model access, and S3 bucket name.  
2. Preferred image provider + API key availability.  
3. Whether Wave 0 (tests + retry/timeout) should ship before Wave 1.  
4. First affiliate network and first publish platform priorities.

---

## 11. Audit integrity note

This audit is based on **static inspection** of the Fookin Clipped tree under `/home/workdir/artifacts/Fookin Clipped` (~2.6k lines of Python + Next bridge). Classification **1 (tested)** is unused because no automated or recorded integration test suite exists in-repo. Runtime verification against live Ollama/AWS should be a separate test report.
