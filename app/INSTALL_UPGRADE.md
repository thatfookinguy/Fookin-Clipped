# Fookin Clipped Full Upgrade – Install Guide

This upgrade adds:
- Persistent production queue + background worker
- Local Ollama script & scene planning
- Voiceover (Windows Speech Synthesis + neural fallbacks)
- MP4 rendering via FFmpeg
- Job status tracking
- Foundation for high-quality AI video providers

---

## Architecture

```
Next.js Frontend (AI Video Studio)
        │
        ▼  /api/jobs  (bridge)
Fookin Clipped Backend  (Python)
  ├── Persistent Queue (SQLite)
  ├── Background Workers
  ├── Ollama (local LLM)
  ├── Voice Service (SAPI / edge-tts)
  ├── FFmpeg Renderer
  └── AI Video Foundation (Runway/Kling/Luma/local)
```

---

## 1. Start Fookin Clipped Backend

```bash
cd Fookin Clipped
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt

# Optional but recommended – local LLM
ollama pull llama3.2

python main.py
```

Backend runs at: **http://localhost:8741**  
Swagger docs: **http://localhost:8741/docs**

---

## 2. Upgrade the Next.js AI Video Studio

From your existing project root (`C:\Users\Administrator\ai-video-studio` or equivalent):

```powershell
# Stop the dev server (Ctrl+C)

# Backup
Copy-Item .\src\app\page.tsx .\src\app\page.tsx.bak -Force
Copy-Item .\src\app\api\jobs\route.ts .\src\app\api\jobs\route.ts.bak -Force -ErrorAction SilentlyContinue

# Copy bridge files
Copy-Item <path-to>\Fookin Clipped\bridge\page.tsx .\src\app\page.tsx -Force
Copy-Item <path-to>\Fookin Clipped\bridge\nextjs_jobs_route.ts .\src\app\api\jobs\route.ts -Force

# Optional: tell the bridge where Fookin Clipped lives
# Create or edit .env.local
echo FOOKIN_CLIPPED_URL=http://127.0.0.1:8741 >> .env.local
echo USE_FOOKIN_CLIPPED=true >> .env.local
```

Then:

```bash
npm run dev
```

Open **http://localhost:3000**

---

## 3. End-to-End Test

1. Create a project in the dashboard.
2. Click **Queue for production**.
3. Watch the Production queue – status will move through:
   - queued → planning → voiceover → rendering → completed
4. When completed, a **Download MP4** button appears.

---

## Environment Variables (Fookin Clipped)

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama |
| `OLLAMA_MODEL` | `llama3.2` | Model name |
| `VOICE_ENGINE` | `auto` | `windows` / `edge` / `pyttsx3` |
| `DEFAULT_VOICE` | `en-US-JennyNeural` | Voice ID |
| `FFMPEG_PATH` | `ffmpeg` | Path to ffmpeg |
| `AI_VIDEO_PROVIDER` | `none` | `none` / `local` / `runway` / `kling` / `luma` |
| `ENABLE_AI_VIDEO` | `false` | Master switch for AI clips |
| `MAX_CONCURRENT_JOBS` | `2` | Worker concurrency |

---

## Pipeline Stages

| Stage | Status | Engine |
|-------|--------|--------|
| 1 | planning | Ollama local LLM |
| 2 | voiceover | Windows SAPI / edge-tts |
| 3 | ai_video | Optional AI video provider |
| 4 | rendering | FFmpeg |
| 5 | completed | Final MP4 in `output/` |

---

## Files Added / Updated

**Fookin Clipped (Python backend)**
- `main.py` – FastAPI + worker startup
- `core/queue.py` + `core/database.py` – persistent queue
- `services/ollama_service.py`
- `services/voice_service.py`
- `services/ffmpeg_service.py`
- `services/ai_video_foundation.py`
- `workers/production_worker.py`

**Bridge (drop into Next.js)**
- `bridge/page.tsx` → `src/app/page.tsx`
- `bridge/nextjs_jobs_route.ts` → `src/app/api/jobs/route.ts`

---

Fookin Clipped is now the production engine behind AI Video Studio.
