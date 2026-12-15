MarketXyn Studios — install overlay
====================================

This pack overlays MarketXyn desk + operator + studios onto openreel-video.

Quick start
-----------
1. Clone / open your openreel-video fork.
2. Copy files/ contents into the repo root (merge).
3. Optional: run INSTALL.ps1 from this folder (Windows) or apply paths manually.
4. Start operator API: node apps/web/server/mx-api-server.mjs
5. Wire entry to AppMarketXyn (or use the provided AppMarketXyn.tsx as main shell).

Key paths
---------
apps/web/src/AppMarketXyn.tsx
apps/web/src/components/marketxyn/*
apps/web/src/components/editor/marketxyn/*
apps/web/src/lib/operator/*
apps/web/src/lib/mx-engine/*
apps/web/server/mx-api-server.mjs
modal/operator_app.py

Tagline: Create · Automate · Profit
