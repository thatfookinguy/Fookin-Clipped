# Cloudflare deploy (git-connected)

Repo: thatfookinguy/Fookin-Clipped, branch main. DNS already on Cloudflare
(jonah/samara.ns.cloudflare.com). Do NOT touch api (DNS only), MX,
autodiscover, _dmarc, _domainconnect records.

Both projects ended up as Cloudflare **Workers with static assets**
(Workers Builds, git-connected), not Pages. Pushes to main auto-build both.

## 1. Landing — fookinclipped.com + home.fookinclipped.com (LIVE)
- Worker name: fookin-clipped
- Root directory: landing (assets directory), no build command
- Deploy command: npx wrangler deploy
- Custom domains: fookinclipped.com, home.fookinclipped.com

## 2. Studio desk — app.fookinclipped.com
The repo stores only the studio overlay; the build restores full upstream
OpenReel at the pinned commit, then builds the web app. The prebuilt dist
(53MB, 21MB WASM binary) is intentionally not committed.
- Worker name: fookin-clipped-app
- Root directory: / (repo root)
- Build command:
  export NODE_OPTIONS=--max-old-space-size=4096 && bash scripts/restore-studio.sh && cd studio && corepack enable && pnpm install --no-frozen-lockfile && pnpm --filter @openreel/web build
  (NODE_OPTIONS must be in the command; dashboard variables are runtime-only
  and vite OOMs at the default 2GB heap without it.)
- Deploy command:
  npx wrangler deploy --config wrangler-app.jsonc
  (wrangler-app.jsonc sets name, compatibility_date, assets directory
  studio/apps/web/dist, and SPA not_found_handling. Do NOT use bare
  --assets flags: upstream public/_redirects "/* /index.html 200" is
  rejected by Workers static assets as an infinite loop; restore-studio.sh
  strips it and the config's single-page-application handling replaces it.)
- Build variable: VITE_MX_ENGINE_URL=https://api.fookinclipped.com
- Custom domain: app.fookinclipped.com
- COOP/COEP headers ship via studio/apps/web/public/_headers in the build
  (supported by Workers static assets).

Notes: desk build is heavy (upstream fetch + ~1000 packages + Vite, ~3 min).
Engine stays on EC2 at api.fookinclipped.com.
