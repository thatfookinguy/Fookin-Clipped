#!/usr/bin/env bash
# Pre-start checks for Fookin Clipped (used by systemd ExecStartPre)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

fail() { echo "PREFLIGHT FAIL: $*" >&2; exit 1; }
ok()   { echo "PREFLIGHT OK: $*"; }

# Python venv
[[ -x "$ROOT/.venv/bin/python" ]] || fail "venv missing – run deploy/install-linux.sh"

# FFmpeg required for rendering
command -v ffmpeg >/dev/null 2>&1 || fail "ffmpeg not found in PATH"
command -v ffprobe >/dev/null 2>&1 || fail "ffprobe not found in PATH"
ok "ffmpeg $(ffmpeg -version 2>&1 | head -1)"

# Writable dirs
for d in jobs output logs; do
  mkdir -p "$ROOT/$d"
  [[ -w "$ROOT/$d" ]] || fail "not writable: $ROOT/$d"
done
ok "data directories writable"

# Ollama is optional at start (worker will retry), but warn
if command -v curl >/dev/null 2>&1; then
  if curl -sf --max-time 2 "${OLLAMA_BASE_URL:-http://127.0.0.1:11434}/api/tags" >/dev/null 2>&1; then
    ok "Ollama reachable"
  else
    echo "PREFLIGHT WARN: Ollama not reachable – planning stage will fail until it is up"
  fi
fi

ok "preflight passed"
exit 0
