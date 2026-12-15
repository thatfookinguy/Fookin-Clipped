AI Video Studio — Full Unified Upgrade (Persistence + Production Queue + Fookin Clipped)

This package merges:
  • Persistent project storage (both earlier milestones)
  • Production queue API
  • Live job status + progress
  • Bridge to Fookin Clipped backend (Ollama + Voice + FFmpeg)

═══════════════════════════════════════════════════════════════
INSTALL
═══════════════════════════════════════════════════════════════

1. Stop the Next.js dev server (Ctrl+C).

2. From your project root (C:\Users\Administrator\ai-video-studio):

   # Backup
   Copy-Item .\src\app\page.tsx .\src\app\page.tsx.bak -Force -ErrorAction SilentlyContinue
   Copy-Item .\src\app\api\projects\route.ts .\src\app\api\projects\route.ts.bak -Force -ErrorAction SilentlyContinue
   Copy-Item .\src\app\api\jobs\route.ts .\src\app\api\jobs\route.ts.bak -Force -ErrorAction SilentlyContinue

   # Copy unified files
   # (adjust source path to where you extracted Fookin Clipped)
   $src = "C:\path\to\Fookin Clipped\bridge\src"

   New-Item -ItemType Directory -Force -Path .\src\lib | Out-Null
   New-Item -ItemType Directory -Force -Path .\src\app\api\projects | Out-Null
   New-Item -ItemType Directory -Force -Path .\src\app\api\jobs | Out-Null

   Copy-Item "$src\lib\project-store.ts"          .\src\lib\project-store.ts -Force
   Copy-Item "$src\app\api\projects\route.ts"     .\src\app\api\projects\route.ts -Force
   Copy-Item "$src\app\api\jobs\route.ts"         .\src\app\api\jobs\route.ts -Force
   Copy-Item "$src\app\page.tsx"                  .\src\app\page.tsx -Force

3. Create / update .env.local:

   FOOKIN_CLIPPED_URL=http://127.0.0.1:8741
   USE_FOOKIN_CLIPPED=true

4. Start Fookin Clipped backend (separate terminal):

   cd Fookin Clipped
   .venv\Scripts\activate
   python main.py

5. Start Next.js:

   npm run dev

6. Open http://localhost:3000
   - Create a project → it persists in data/projects.json
   - Click "Queue for production" → job goes to Fookin Clipped
   - Watch status advance (planning → voiceover → rendering → completed)
   - Download the finished MP4

═══════════════════════════════════════════════════════════════
WHAT WAS UNIFIED
═══════════════════════════════════════════════════════════════

From ai-video-studio-persistence.zip:
  ✓ Atomic JSON writes (tmp + rename)
  ✓ project-store module

From ai-video-studio-persistent-storage.zip:
  ✓ Full project fields (name, prompt, format, voiceover)
  ✓ Force-dynamic API routes

From ai_video_studio_production_queue.zip:
  ✓ Jobs API + queue UI
  ✓ "Queue for production" flow

From Fookin Clipped:
  ✓ Real background worker
  ✓ Ollama script/scene planning
  ✓ Windows speech / neural voiceover
  ✓ FFmpeg MP4 rendering
  ✓ AI video provider foundation

═══════════════════════════════════════════════════════════════
DATA FILES
═══════════════════════════════════════════════════════════════

  data/projects.json   – saved projects
  data/jobs.json       – local job mirror

These are single-user prototype stores. Replace with a real database
before multi-user or public deployment.
