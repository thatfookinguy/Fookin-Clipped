# Fookin Clipped

AI clipping + ad/shorts production desk. Upload a long video, AI transcribes
it, finds the moments, and cuts vertical 9:16 clips with burned captions —
plus brand kit, ad pack, offer vault, publish hub, digital products, story
tools, and the full OpenReel timeline editor when you need it.

## Layout
- `studio/` — Chris's MarketXyn Studios tree (OpenReel fork, MIT) rebranded
  to Fookin Clipped: command desk + Operator (Frank), Clip pack, Brand kit,
  Ad Pack, Offer vault, Publish, Digital products, Story. Internal
  identifiers (components/marketxyn, mx-engine) kept working.
- `app/` — production engine (from AdFlux): FastAPI + persistent queue +
  workers, clipping pipeline (ingest → faster-whisper/OpenAI transcription →
  LLM or heuristic highlight scoring → FFmpeg vertical/square exports with
  burned captions), voiceover, image/AI-video provider hooks, publishing.
  Serves a simple upload UI at `/` and the studio engine API at `/v1/*`
  (the desk's mx-engine client already points at http://127.0.0.1:8741).

## Run the engine
```bash
cd app
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # optional; defaults work with no keys
.venv/bin/python main.py        # http://127.0.0.1:8741
```
No keys needed for clipping: transcription is local faster-whisper
(`WHISPER_LOCAL_MODEL=tiny|base|small`, default base), highlight scoring
falls back to hook heuristics + scene/audio-peak signals. Set
`OPENROUTER_API_KEY` + `LLM_PROVIDER=openrouter` for AI scoring/scripts,
`OPENAI_API_KEY` + `WHISPER_PROVIDER=openai` for Whisper API.

## Restore the full studio tree (first clone)
This repo tracks only the Fookin Clipped overlay on OpenReel (51 files
under `studio/`), the engine (`app/`), and docs. The other ~4,700 studio
files — including all binary assets (fonts, ONNX models, sample media) —
are byte-identical to OpenReel at pinned commit
`b8f00fd2f1aa3b40baaf5730eb34ca7ca1cd396f`, so they are fetched, not
duplicated:
```bash
bash scripts/restore-studio.sh   # clones OpenReel @ pinned commit, applies overlay
```

## Run the studio desk
```bash
cd studio && pnpm install && pnpm --filter @openreel/web dev
# Operator API (optional, needs OPENROUTER_API_KEY in env):
node studio/apps/web/server/mx-api-server.mjs
```

## Secrets
Env-only, never committed. The GitHub repo is public — keep keys in
`.env`/deployment secrets and consider making it private while building.

## Deploy plan (not done yet)
Engine → Render (Dockerfile in app/; binds Render's injected `PORT`,
falls back to `API_PORT` 8741 locally), desk/editor → Cloudflare Pages.
Build the desk with `VITE_MX_ENGINE_URL=https://<engine>.onrender.com`
so it talks to the deployed engine instead of localhost (a per-user
override still lives in Settings → Engine URL). Set
`OPENROUTER_API_KEY` in deployment secrets for Operator + AI scoring;
clipping itself works with no keys (local whisper, edge voice).

## Pipeline: yt-dlp -> clips -> Postiz
- **Ingest**: paste any video URL — yt-dlp (already in the engine) downloads it,
  or upload a file. Only clip content you own or have rights to.
- **Clip**: faster-whisper transcript -> highlight scoring -> vertical 9:16 +
  square exports with burned captions, title/hashtags package.
  ClipsAI (MIT) is an optional alternate clip-finder for podcast/talking-head
  content (`CLIPSAI_ENABLED`, heavy deps: whisperx + Hugging Face token for
  speaker reframing) — off by default, our finder covers the general case.
- **Publish**: Postiz bridge (`GET /postiz/status`, `POST /postiz/publish`).
  Postiz is AGPL, so it runs as its own service (Cloud or self-hosted Docker)
  and we call its public API — set `POSTIZ_API_URL` + `POSTIZ_API_KEY` in the
  engine .env, connect channels inside Postiz, then finished clips schedule
  across TikTok/YouTube/Instagram/X/etc. from one call.


## Owner account (unlimited)

Set in the engine server `.env` only (never commit, never chat):

```
OWNER_EMAIL=you@example.com
OWNER_PASSWORD=<invent a strong password>
```

Restart the engine (`git pull`, then restart the compose service on EC2).
On startup the owner is created — or promoted if that email already
registered — as admin + Pro: unlimited clips, all plan features,
priority rendering. `OWNER_RESET_PASSWORD=true` resets the password to
`OWNER_PASSWORD` on next startup (set it back to `false` after).
Log in via `POST /auth/login`; `GET /auth/me` shows
`is_admin: true, unlimited: true, clip_limit: null`.
Plan limits (Free 3 / Creator 100 / Pro 300 clips/mo) are enforced on
clip creation for logged-in users. Set `REQUIRE_AUTH_FOR_CLIPS=true`
once desk login is wired to require an account for every clip.

## AI Generate (MuAPI model picker)
Desk → AI Generate: pick curated MuAPI image/video/lipsync models
(search, favorites, credit guide) or enter any MuAPI catalog slug.
Fookin HD defaults engraved; each generation counts as one plan clip
(owner unlimited, login required). Engine: `POST /generate/image|video|lipsync`,
`GET /generate/status`, `GET /generate/{id}`, `GET /generate/{id}/file`.
Needs `MUAPI_API_KEY` in the engine server `.env` + restart.
