#!/usr/bin/env bash
# Install Fookin Clipped for 24/7 Linux deployment
set -euo pipefail

APP_USER="${APP_USER:-fookin-clipped}"
APP_DIR="${APP_DIR:-/opt/fookin-clipped}"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Fookin Clipped Linux install"
echo "    APP_DIR=$APP_DIR  APP_USER=$APP_USER"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root (sudo)." >&2
  exit 1
fi

# System packages
export DEBIAN_FRONTEND=noninteractive
if command -v apt-get >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq python3 python3-venv python3-pip ffmpeg curl
elif command -v dnf >/dev/null 2>&1; then
  dnf install -y python3 python3-pip ffmpeg curl
elif command -v yum >/dev/null 2>&1; then
  yum install -y python3 python3-pip ffmpeg curl
else
  echo "Install python3, venv, ffmpeg, curl manually for your distro."
fi

# User
if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
  echo "Created user $APP_USER"
fi

# App tree
mkdir -p "$APP_DIR"
rsync -a --delete \
  --exclude '.venv' \
  --exclude 'jobs/*' \
  --exclude 'output/*' \
  --exclude '*.db' \
  --exclude '__pycache__' \
  --exclude '.git' \
  "$REPO_DIR/" "$APP_DIR/"

mkdir -p "$APP_DIR"/{jobs,output,logs}
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# Venv + deps
sudo -u "$APP_USER" bash -c "
  cd '$APP_DIR'
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
"

# Env file
if [[ ! -f "$APP_DIR/.env" ]]; then
  cat > "$APP_DIR/.env" << 'EOF'
APP_ENV=production
LOG_LEVEL=INFO
API_HOST=0.0.0.0
API_PORT=8741
MAX_CONCURRENT_JOBS=2
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
VOICE_ENGINE=polly
DEFAULT_VOICE=Joanna
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
POLLY_ENGINE=neural
IMAGE_PROVIDER=openai
IMAGE_API_KEY=
ENABLE_IMAGE_GEN=true
AI_VIDEO_PROVIDER=disabled
ENABLE_AI_VIDEO=false
AI_VIDEO_API_KEY=
AWS_S3_OUTPUT_BUCKET=
AWS_S3_OUTPUT_PREFIX=fookin-clipped-outputs/
FFMPEG_PATH=ffmpeg
EOF
  chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
  chmod 640 "$APP_DIR/.env"
  echo "Created $APP_DIR/.env – edit as needed"
fi

# Scripts executable
chmod +x "$APP_DIR"/deploy/*.sh "$APP_DIR"/start.sh "$APP_DIR"/cli.py 2>/dev/null || true

# systemd
cp "$APP_DIR/deploy/fookin-clipped.service" /etc/systemd/system/fookin-clipped.service
# Fix paths if APP_DIR differs from default
sed -i "s|/opt/fookin-clipped|$APP_DIR|g" /etc/systemd/system/fookin-clipped.service
sed -i "s|User=fookin-clipped|User=$APP_USER|g" /etc/systemd/system/fookin-clipped.service
sed -i "s|Group=fookin-clipped|Group=$APP_USER|g" /etc/systemd/system/fookin-clipped.service

systemctl daemon-reload
systemctl enable fookin-clipped.service
systemctl restart fookin-clipped.service

sleep 2
systemctl --no-pager status fookin-clipped.service || true

echo ""
echo "==> Install complete"
echo "    systemctl status fookin-clipped"
echo "    journalctl -u fookin-clipped -f"
echo "    curl http://127.0.0.1:8741/health"
echo "    curl http://127.0.0.1:8741/ready"
