# Fookin Clipped

**Create · Automate · Profit**

This branch adds the Fookin Clipped layer on OpenReel:

- **Command desk** + Operator chat (Frank) with local fallback and Modal-ready API
- **Ad Pack**, Offer vault, Clip pack, Publish hub
- Story, Page, Digital Products studios
- `packages/affiliate-studio`, `packages/bedrock-gateway`
- `apps/web/server/mx-api-server.mjs` + `modal/operator_app.py`
- Engine client bridge for clips / affiliate plan jobs

## Run desk

1. Install deps as usual for openreel-video.
2. Optional API: `node apps/web/server/mx-api-server.mjs` (port 8787).
3. Point the app at `AppMarketXyn` (see install pack / entry wiring).
4. Optional cloud: `modal deploy modal/operator_app.py` then set `MX_MODAL_URL`.

## Branch

- `marketxyn-studios` — Fookin Clipped updates
- Merge into `main` when ready

## Install zip

See `marketxyn-install` artifacts / `INSTALL.ps1` for a drop-in file overlay.
