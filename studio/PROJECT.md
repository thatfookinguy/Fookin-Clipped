# Fookin Clipped — Project File

**Repo:** `thatfookinguy/openreel-video`  
**Branch:** `marketxyn-studios` (source of truth for Fookin Clipped work)  
**Product chrome:** Fookin Clipped (Create · Automate · Profit)  
**User brands:** Brand kit (logos, clips, voice) — not the software name

---

## What this is

AI production desk on top of OpenReel:
- Command desk + Operator (Frank)
- Clip pack (Clipster-style brief → idea fit → sources → clip job)
- Brand kit (your logos/clips for products)
- Ad Pack, Offer vault, Publish, Digital products, Story, Page outline
- Timeline bay = full OpenReel editor when needed

---

## Folder map (where to edit)

```
apps/web/
  src/
    AppMarketXyn.tsx              # product shell entry
    components/marketxyn/         # desk chrome (shell, home, brand nav, CSS)
    components/editor/marketxyn/  # studios (Clip, Brand, AdPack, Products…)
    lib/brand/store.ts            # user brand kits (localStorage for now)
    lib/mx-engine/client.ts       # engine HTTP client
    lib/operator/                 # local operator helpers
  server/
    mx-api-server.mjs             # Operator API → Modal / OpenRouter
  public/
    manifest.json                 # Fookin Clipped PWA (APK / TWA)
    .well-known/assetlinks.json   # Android TWA verification stub
    brand/                        # Fookin Clipped product logos/splash

engine/
  config/settings.py              # LLM_PROVIDER, keys
  services/llm_service.py         # Ollama + OpenRouter router
  services/ollama_service.py
  .env.example

modal/
  operator_app.py                 # cloud operator endpoint

packages/
  affiliate-studio/               # affiliate crew helpers
  bedrock-gateway/                # parked until new AWS account

docs/
  MARKETXYN_AI.md                 # AI wiring notes
  AUTOMATION.md                   # scheduled / Grok automation runbook
  ANDROID.md                      # Bubblewrap TWA APK build
  MARKETXYN_STATUS.md             # feature + APK checklist

PROJECT.md                        # this file — always read first
```

---

## Environment / secrets

Never commit keys.

| Variable | Where | Purpose |
|----------|--------|--------|
| `OPENROUTER_API_KEY` | API server / Base44 Secrets | Operator + Clip AI |
| `OPENROUTER_MODEL` | optional | default model id |
| `MX_MODAL_URL` | optional | Modal operator URL |
| `LLM_PROVIDER` | engine `.env` | `openrouter` or `ollama` |
| `mx_engine_url` | browser localStorage | default `http://127.0.0.1:8741` |

Bedrock: **parked** until new AWS account.

---

## Local run (desktop)

```bash
# Web
cd apps/web && npm install && npm run dev

# Operator API (OpenRouter)
export OPENROUTER_API_KEY=sk-or-v1-...
node apps/web/server/mx-api-server.mjs

# Engine (clips) — when implemented fully
cd engine && cp .env.example .env && pip install -r requirements.txt && python main.py
```

---

## Build rules for Grok / agents

1. Prefer branch **`marketxyn-studios`**. Do not overwrite unrelated OpenReel core unless asked.
2. Fookin Clipped UI lives under `components/marketxyn` + `components/editor/marketxyn`.
3. User **Brand kit** ≠ product chrome. Logos/clips go through `lib/brand/store.ts`.
4. AI calls: Operator path / OpenRouter first; local keyword fallback only if offline.
5. Clip pack brief: support bulk paste for requirements + exclusions.
6. Mobile: responsive desk first; Timeline is secondary on small screens.
7. Push small, focused commits. Summarize what changed in the commit message.
8. Android APK = Bubblewrap TWA against hosted desk (`docs/ANDROID.md`). Package `com.marketxyn.studios`.

---

## Priority backlog

1. OpenRouter live end-to-end (Operator + Clip idea/fit)
2. Engine clip job: URL → real output file
3. Upload path for local video/song to engine
4. Brand defaults auto-fill Clip Pack + Ad Pack
5. Deploy desk HTTPS + Bubblewrap test APK
6. Base44 / phone preview + secrets
7. Dream and Doodle / Fookin Clipped product modes
8. Cloud persist brands (leave localStorage until then)

---

## Definition of done (near-term)

- [ ] Operator replies via OpenRouter with key set
- [ ] Clip pack: paste brief → AI idea → fit score → job on public URL
- [ ] Brand kit: logo + clip attach on Digital products
- [ ] Phone can open published desk URL and use Operator
- [ ] Test APK installs Fookin Clipped desk (see `docs/ANDROID.md`)

---

## Do not

- Put API keys in client source
- Rename the whole product to a customer brand
- Re-enable Bedrock until AWS account is ready
- Treat Timeline as required for mobile MVP
- Commit keystores or Bubblewrap passwords
