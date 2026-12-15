# Fookin Clipped — Ready to Run

## What you need installed

1. **Python 3.11+**  
2. **FFmpeg** on PATH (`ffmpeg -version`)  
3. **yt-dlp** (for YouTube/TikTok links): `pip install yt-dlp` or `winget install yt-dlp`  
4. **Ollama** (optional but recommended for local LLM) — https://ollama.com/download  
5. **Node.js 18+** (only if you want the web UI)

---

## 1. Backend (required)

### Windows (PowerShell)

```powershell
cd Fookin Clipped
copy .env.example .env
# Edit .env — at minimum set LLM + any API keys you have

.\start.ps1
```

### Manual

```powershell
cd Fookin Clipped
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install yt-dlp
python main.py
```

- API: http://127.0.0.1:8741  
- Docs: http://127.0.0.1:8741/docs  

---

## 2. Ollama — which model to download

Pick **one** based on your PC:

| Your RAM | Download this | Command |
|----------|----------------|---------|
| **8 GB** | Llama 3.2 3B (fast, good enough) | `ollama pull llama3.2` |
| **16 GB** (recommended) | Llama 3.1 8B or Qwen2.5 7B | `ollama pull llama3.1:8b` |
| **16–32 GB** (best local quality) | Qwen2.5 14B | `ollama pull qwen2.5:14b` |
| Weak / CPU-only | Llama 3.2 1B / 3B | `ollama pull llama3.2:3b` |

**Recommended default for most people:**

```bash
ollama pull llama3.1:8b
```

Then in `.env`:

```bash
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.1:8b
```

**Or skip Ollama** and use OpenRouter (cloud):

```bash
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct
```

Used for: script planning, highlight picking, titles, descriptions, hashtags.  
Not used for: watching video pixels (Whisper does speech-to-text).

---

## 3. Useful API keys (optional but powerful)

```bash
# Whisper transcription (much better clips)
WHISPER_PROVIDER=openai
OPENAI_API_KEY=sk-...

# Polly voiceovers
VOICE_ENGINE=polly
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1

# Image gen for full video projects
IMAGE_PROVIDER=openai
IMAGE_API_KEY=sk-...
ENABLE_IMAGE_GEN=true

# Keep AI video off until you pick a provider
AI_VIDEO_PROVIDER=disabled
ENABLE_AI_VIDEO=false

# Social posting — stay dry-run until apps are approved
PUBLISH_DRY_RUN=true
```

Without Whisper key, clipping still runs using time windows (weaker highlights).

---

## 4. Web UI (optional)

```bash
cd Fookin Clipped/bridge
# if this is a full Next app:
npm install
# set API URL
echo NEXT_PUBLIC_FOOKIN_CLIPPED_API_URL=http://127.0.0.1:8741 > .env.local
npm run dev
```

Or copy `bridge/page.tsx` + API routes into your existing Next.js app (see INSTALL_UPGRADE.md).

UI tabs:
- **Clipping** — upload file or paste link → 15–30s social clip  
- **Create video** — full production projects  

---

## 5. Quick tests

```bash
# Health
curl http://127.0.0.1:8741/health

# Clip from URL
curl -X POST http://127.0.0.1:8741/clips ^
  -H "Content-Type: application/json" ^
  -d "{\"title\":\"Test\",\"source_url\":\"https://example.com/video.mp4\",\"target_duration_min\":15,\"target_duration_max\":30}"
```

Outputs land in `Fookin Clipped/output/{job_id}.mp4` (+ `_square.mp4`).

---

## Pipeline reminder

**Clip:** download/upload → Whisper → LLM highlights → FFmpeg cut → captions → 9:16 + 1:1 export  

**Full video:** LLM script → images → Polly → FFmpeg  

**Publish:** queue → **you approve** → Facebook / Instagram / TikTok APIs  
