# Fookin Clipped – AI Video Production Engine

**Full production upgrade for AI Video Studio**

Persistent Queue • Background Workers • Local Ollama • Windows Voice • FFmpeg MP4 • AI Video Foundation

---

## Features

| Feature | Status |
|---------|--------|
| Persistent production queue (SQLite) | ✅ |
| Background worker pool | ✅ |
| Local Ollama script & scene planning | ✅ |
| Voiceover (Windows SAPI / edge-tts / pyttsx3) | ✅ |
| MP4 rendering via FFmpeg | ✅ |
| Job status tracking + progress | ✅ |
| AI video provider foundation (Runway/Kling/Luma/local) | ✅ |
| Next.js bridge (drop-in for AI Video Studio) | ✅ |

---

## Quick Start (Backend)

```bash
cd Fookin Clipped
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

API: **http://localhost:8741**  
Docs: **http://localhost:8741/docs**

---

## Connect to AI Video Studio (Next.js)

See **INSTALL_UPGRADE.md** for the full drop-in procedure.

Short version:
1. Copy `bridge/page.tsx` → `src/app/page.tsx`
2. Copy `bridge/nextjs_jobs_route.ts` → `src/app/api/jobs/route.ts`
3. Set `FOOKIN_CLIPPED_URL=http://127.0.0.1:8741` in `.env.local`
4. `npm run dev`

---

## Project Structure

```
Fookin Clipped/
├── main.py                          # FastAPI + worker bootstrap
├── config/settings.py               # All configuration
├── core/
│   ├── database.py                  # SQLite async persistence
│   └── queue.py                     # Persistent production queue
├── models/schemas.py                # Job, Scene, Script models
├── services/
│   ├── ollama_service.py            # Local LLM planner
│   ├── voice_service.py             # Windows SAPI + fallbacks
│   ├── ffmpeg_service.py            # Scene assembly + MP4
│   └── ai_video_foundation.py       # Pluggable AI video providers
├── workers/production_worker.py     # Background pipeline
├── bridge/
│   ├── page.tsx                     # Upgraded Next.js dashboard
│   └── nextjs_jobs_route.ts         # Bridge API route
├── jobs/                            # Per-job working dirs
└── output/                          # Final MP4 files
```

---

## Pipeline

```
Enqueue → Claim → Ollama Planning → Voiceover → (optional AI clips) → FFmpeg Render → Completed
```

---

## Create a job directly

```bash
curl -X POST http://localhost:8741/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Future of Creative AI",
    "prompt": "A cinematic short about AI transforming video production",
    "style": "cinematic, dark, futuristic",
    "max_scenes": 6,
    "priority": 10
  }'
```

---

**Fookin Clipped is production-ready.**  
See `INSTALL_UPGRADE.md` to wire it into your existing AI Video Studio.
