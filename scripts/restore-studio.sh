#!/usr/bin/env bash
# Restore the full Fookin Clipped studio tree.
#
# This repo stores only the Fookin Clipped overlay on top of OpenReel
# (51 files under studio/) plus the engine (app/). The remaining ~4,700
# upstream OpenReel files — including all binary assets (fonts, ONNX
# models, sample media) — are byte-identical to upstream at the pinned
# commit below, so they are fetched instead of duplicated here.
set -euo pipefail
cd "$(dirname "$0")/.."

PINNED_COMMIT="b8f00fd2f1aa3b40baaf5730eb34ca7ca1cd396f"
# Chris's fork first (same commit), upstream as fallback.
SOURCES=(
  "https://github.com/thatfookinguy/openreel-video.git"
  "https://github.com/Augani/openreel-video.git"
)

# Rebrand user-visible OpenReel strings to Fookin Clipped. Upstream files
# are not duplicated in the overlay, so this runs on the restored tree
# (idempotent). Only standalone "OpenReel" is replaced — internal
# identifiers (window.openreel, @openreel/web, OpenReelLogo, .oreel
# extensions) are untouched. MIT attribution stays in the About dialog.
rebrand_studio() {
  local src=studio/apps/web/src
  grep -rlE 'OpenReel([^A-Za-z0-9_]|$)|Open Reel Video' "$src" \
      --include='*.ts' --include='*.tsx' 2>/dev/null \
    | grep -v 'components/marketxyn/' | grep -v '\.test\.' \
    | xargs -r perl -i -pe \
        's/Open Reel Video/Fookin Clipped/g; s/OpenReel(?![A-Za-z0-9_])/Fookin Clipped/g'
  # Welcome screen: tagline + mascot mark instead of the upstream logo.
  local welcome="$src/components/welcome/WelcomeScreen.tsx"
  perl -i -pe 's/From idea to export\./Good clips. Zero filter./' "$welcome"
  perl -i -pe 's{<OpenReelLogo className="w-full h-full" />}{<img src={MASCOT_MARK} alt="Fookin Clipped mascot" className="w-full h-full rounded-full object-cover" />}' "$welcome"
  # Drop the now-unused upstream logo component (tsc noUnusedLocals).
  perl -0777 -i -pe 's/const OpenReelLogo:.*?^\)\;\n//ms' "$welcome"
  grep -q 'MASCOT_MARK' "$welcome" && ! grep -q 'mascot-mark' "$welcome" && \
    perl -i -pe 's{^(import \{ useT \} from "\@openreel/i18n/react";)$}{$1\nimport { MASCOT_MARK } from "../marketxyn/mascot-mark";}' "$welcome"
  # About: tagline + keep the MIT/OpenReel attribution (restore it after
  # the generic pass so re-runs stay correct).
  local about="$src/components/editor/AboutDialog.tsx"
  perl -i -pe 's/An open source video editor for the browser and desktop\./Good clips. Zero filter. Built on the open-source OpenReel editor (MIT)./' "$about"
  perl -i -pe 's/Built on the open-source Fookin Clipped editor/Built on the open-source OpenReel editor/' "$about"
  # Purple accent tokens (was upstream emerald) in the editor theme.
  perl -i -pe 's/#10b981/#a855f7/g; s/#059669/#9333ea/g; s/rgba\(16, 185, 129,/rgba(168, 85, 247,/g; s/#e6f9f1/#f3e8ff/g; s/--ring: 160 84% 39%/--ring: 271 81% 56%/g; s/--ring: 158 64% 52%/--ring: 271 91% 65%/g; s/oklch\(0\.30 0\.03 162\)/oklch(0.30 0.08 305)/g' \
    "$src/index.css"
}

if [ -f studio/package.json ] && [ -d studio/apps/web/src/components/editor ]; then
  # Still strip the upstream SPA _redirects (see below) on re-runs.
  rm -f studio/apps/web/public/_redirects
  rebrand_studio
  echo "studio/ already looks restored. Nothing to do."
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
ok=""
for src in "${SOURCES[@]}"; do
  echo "Fetching OpenReel @ $PINNED_COMMIT from $src ..."
  if git clone --filter=blob:none --no-checkout "$src" "$TMP/openreel" 2>/dev/null \
     && git -C "$TMP/openreel" checkout -q "$PINNED_COMMIT" 2>/dev/null; then
    ok=1; break
  fi
  rm -rf "$TMP/openreel"
done
[ -n "$ok" ] || { echo "Could not fetch OpenReel from any source." >&2; exit 1; }

# Upstream tree first (minus its .git and the top-level icons/ dump the
# studio build does not use), then the Fookin Clipped overlay on top.
# NOTE: exclude must be ./icons only — a bare --exclude=icons matches at
# any depth and strips apps/web/src/icons (lucide-compat etc.) and
# apps/web/public/icons, breaking the TypeScript build.
mkdir -p studio "$TMP/overlay"
# Stash the overlay, lay down upstream, then re-apply the overlay on top
# (3 overlay files modify upstream files: index.html, manifest, main.tsx).
cp -a studio/. "$TMP/overlay/"
( cd "$TMP/openreel" && tar cf - --exclude=.git --exclude=./icons . ) | ( cd studio && tar xf - )
cp -a "$TMP/overlay/." studio/
# Upstream ships public/_redirects ("/* /index.html 200") for Pages-style
# SPA fallback. Cloudflare Workers static assets rejects that rule as an
# infinite redirect loop at deploy time, so strip it; SPA fallback is
# handled by assets.not_found_handling in wrangler-app.jsonc instead.
# public/_headers (COOP/COEP) is supported by Workers assets and stays.
rm -f studio/apps/web/public/_redirects
rebrand_studio
echo "Restored. Next: cd studio && pnpm install && pnpm --filter @openreel/web dev"
