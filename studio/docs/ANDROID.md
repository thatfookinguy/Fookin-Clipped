# Fookin Clipped Android APK (TWA / Bubblewrap)

Fookin Clipped ships as a **phone-first web desk**. The Android APK is a Trusted Web Activity (TWA) that loads the hosted desk — not a full native OpenReel port.

Upstream OpenReel APKs (`com.pythonxi.openreelvideo`) are a separate product and signing channel. Do **not** resign or rebrand those binaries.

## Prerequisites

| Requirement | Notes |
|-------------|--------|
| HTTPS desk URL | e.g. Cloudflare Pages deploy of `apps/web` |
| Fookin Clipped shell live | Branch `marketxyn-studios`; web entry = `AppMarketXyn` |
| JDK 17 | For Bubblewrap / Gradle |
| Android SDK | Android Studio is the easy path |
| Node 18+ | Web build only |

## 1. Build and deploy the desk

```bash
cd apps/web
pnpm install   # or npm ci
pnpm build
# Deploy dist/ to HTTPS (Cloudflare Pages, etc.)
```

Confirm on a phone browser:

- [ ] Command desk + Operator
- [ ] Bottom tabs: Desk · Clips · Brand · Ad Pack · More
- [ ] Safe areas (notch / home indicator)
- [ ] `/manifest.json` shows **Fookin Clipped**

## 2. PWA assets (already in repo)

- `apps/web/public/manifest.json` — Fookin Clipped name, theme `#0b0f17`, `orientation: any`
- `apps/web/index.html` — `viewport-fit=cover`, theme-color, apple status bar
- `apps/web/public/.well-known/assetlinks.json` — stub for package `com.marketxyn.studios`

After first Bubblewrap build, paste the real **SHA-256 cert fingerprint** into `assetlinks.json` and redeploy so the TWA can go full-screen (no Chrome URL bar).

## 3. Bubblewrap init + build

```bash
npm i -g @bubblewrap/cli

mkdir -p ~/marketxyn-android && cd ~/marketxyn-android
bubblewrap init --manifest=https://YOUR-DESK-URL/manifest.json
```

Suggested answers:

- **Package name:** `com.marketxyn.studios`
- **App name:** `Fookin Clipped`
- **Launcher name:** `MarketXyn`
- **Theme color:** `#0b0f17`
- **Background color:** `#0b0f17`
- **Display mode:** `standalone` (TWA)

```bash
bubblewrap build --universalApk
```

Install the generated APK on a device. Keep the keystore and passwords offline — never commit them.

## 4. Digital Asset Links

1. Copy the fingerprint Bubblewrap prints (or from your release keystore).
2. Set it in `apps/web/public/.well-known/assetlinks.json`.
3. Redeploy the site.
4. Verify:  
   `https://YOUR-DESK-URL/.well-known/assetlinks.json`  
   and Google’s statement list tool if needed.

## 5. Operator / API on phone

- Operator calls go through your **deployed** API (or Modal), not `127.0.0.1`.
- Set `OPENROUTER_API_KEY` only on the server / host secrets — never in the client or APK.
- Engine URL: use a public `mx_engine_url` when the clip engine is hosted; local engine will not work inside the APK.

## 6. Definition of done (test APK)

- [ ] APK installs and opens Fookin Clipped desk (not pure OpenReel chrome)
- [ ] Bottom nav works; Timeline under More
- [ ] Safe area padding correct on a notched device
- [ ] Operator reaches OpenRouter when server key is set
- [ ] assetlinks filled so TWA is full-screen (optional for first sideload)

## Package identity

| Field | Value |
|-------|--------|
| Application ID | `com.marketxyn.studios` |
| Product chrome | Fookin Clipped |
| User brands | Brand kit only |

## Related docs

- `PROJECT.md` — product rules and backlog
- `docs/MARKETXYN_AI.md` — AI wiring
- `docs/android-port/` — upstream OpenReel native port notes (reference only; not required for Fookin Clipped TWA)
