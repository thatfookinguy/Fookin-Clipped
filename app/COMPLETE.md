# Fookin Clipped – Complete System

All requested upgrade features are implemented and integrated.

## Original requirements → delivery

| Requirement | Deliverable |
|-------------|-------------|
| Persistent production queue + background worker | `core/queue.py` + `workers/production_worker.py` (SQLite-backed) |
| Local Ollama integration for script & scene planning | `services/ollama_service.py` |
| Voiceover via Windows speech synthesis | `services/voice_service.py` (SAPI + edge-tts + pyttsx3) |
| MP4 rendering through FFmpeg | `services/ffmpeg_service.py` (AI-clip aware) |
| Production files + job-status tracking | DB + API + dashboard progress |
| Foundation for high-quality AI video generation | `services/ai_video_foundation.py` (none / local / runway / kling / luma) |

## Also included

- Full REST API (`main.py`)
- CLI (`cli.py`)
- Next.js drop-in bridge (`bridge/src/…`)
- Unified project persistence (all prior milestones merged)
- Windows + Unix start scripts

## Quick start

### Backend
```powershell
cd Fookin Clipped
.\start.ps1
# or: bash start.sh
```

### CLI examples
```bash
python cli.py health
python cli.py create "My Video" "A short cinematic piece about the ocean at dusk"
python cli.py list
python cli.py watch <job-id>
```

### Next.js (AI Video Studio)
See `bridge/README-INSTALL.txt`. Copy:
- `bridge/src/app/page.tsx` → `src/app/page.tsx`
- `bridge/src/lib/project-store.ts` → `src/lib/project-store.ts`
- `bridge/src/app/api/projects/route.ts` → `src/app/api/projects/route.ts`
- `bridge/src/app/api/jobs/route.ts` → `src/app/api/jobs/route.ts`

`.env.local`:
```
FOOKIN_CLIPPED_URL=http://127.0.0.1:8741
USE_FOOKIN_CLIPPED=true
```

## Pipeline

```
Create project (Next.js)
    → Queue for production
        → Fookin Clipped worker claims job
            → Ollama: script + scenes
            → Voice: full narration audio
            → (optional) AI video clips per scene
            → FFmpeg: assemble + mux → MP4
        → Dashboard shows progress + Download
```

## Optional: enable local AI video placeholders

In `.env` or environment:
```
AI_VIDEO_PROVIDER=local
ENABLE_AI_VIDEO=true
```
Then create jobs with `"enable_ai_video": true`.

## Project tree

```
Fookin Clipped/
├── main.py / cli.py / start.ps1 / start.sh
├── config/settings.py
├── core/database.py  core/queue.py
├── models/schemas.py
├── services/
│   ├── ollama_service.py
│   ├── voice_service.py
│   ├── ffmpeg_service.py
│   └── ai_video_foundation.py
├── workers/production_worker.py
├── bridge/src/…          # Next.js drop-ins
├── jobs/  output/
└── requirements.txt
```

**System is complete and ready for production testing.**
