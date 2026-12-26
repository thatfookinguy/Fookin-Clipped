# Cloudflare Pages deploy (git-connected)

Repo: thatfookinguy/Fookin-Clipped, branch main. DNS already on Cloudflare
(jonah/samara.ns.cloudflare.com). Do NOT touch api (DNS only), MX,
autodiscover, _dmarc, _domainconnect records. Cloudflare replacing the
root @ record when the landing custom domain attaches is expected.

## 1. Landing — fookinclipped.com
- Pages project name: fookin-clipped-landing
- Connect to Git: thatfookinguy/Fookin-Clipped, branch main
- Root directory: landing
- Build command: (leave empty / none)
- Build output directory: /
- Custom domain: fookinclipped.com (fixes the public 525)

## 2. Studio desk — app.fookinclipped.com
The repo stores only the studio overlay; the build restores full upstream
OpenReel at the pinned commit, then builds the web app. The prebuilt dist
(53MB, 21MB WASM binary) is intentionally not committed.
- Pages project name: fookin-clipped
- Connect to Git: thatfookinguy/Fookin-Clipped, branch main
- Root directory: / (repo root)
- Build command:
  bash scripts/restore-studio.sh && cd studio && corepack enable && pnpm install --no-frozen-lockfile && pnpm --filter @openreel/web build
- Build output directory: studio/apps/web/dist
- Environment variable (Production + Preview):
  VITE_MX_ENGINE_URL=https://api.fookinclipped.com
- Custom domain: app.fookinclipped.com
- COOP/COEP headers ship via studio/apps/web/public/_headers in the build.

Notes: first desk build is heavy (upstream fetch + ~800 packages + Vite);
if Pages build times out or OOMs, fallback is Direct Upload of the
prebuilt desk dist zip. Engine stays on EC2 at api.fookinclipped.com.
