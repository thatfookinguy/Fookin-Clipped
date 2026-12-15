# Fookin Clipped – Linux 24/7 Deployment

## Recommended: systemd (bare metal / VM)

```bash
# From the repo root
sudo bash deploy/install-linux.sh

# Ops
sudo systemctl status fookin-clipped
sudo journalctl -u fookin-clipped -f
curl -s http://127.0.0.1:8741/health | jq
curl -s http://127.0.0.1:8741/ready
```

Install does:
- Creates system user `fookin-clipped`
- Installs to `/opt/fookin-clipped`
- Python venv + dependencies
- FFmpeg via apt/dnf
- systemd unit with restart-on-failure, resource limits, hardened sandbox
- Preflight checks before every start

### Config
Edit `/opt/fookin-clipped/.env` then:
```bash
sudo systemctl restart fookin-clipped
```

### Ollama on the same host
```bash
# Install Ollama, then:
ollama pull llama3.2
# Ensure OLLAMA_BASE_URL=http://127.0.0.1:11434 in .env
```

---

## Alternative: Docker Compose

```bash
cd Fookin Clipped
docker compose up -d --build

# Pull a model once
docker exec fookin-clipped-ollama ollama pull llama3.2

docker compose logs -f fookin-clipped
curl -s http://127.0.0.1:8741/ready
```

Data persists in named volumes (`fookin-clipped_jobs`, `fookin-clipped_output`, etc.).

---

## Production hardening checklist

| Item | Status |
|------|--------|
| Auto-restart on crash | systemd `Restart=always` / compose `unless-stopped` |
| Log rotation | loguru 50MB + 14-day retention; journald for stdout |
| Health + readiness probes | `GET /health`, `GET /ready` |
| Preflight (ffmpeg, dirs) | `deploy/preflight.sh` |
| Non-root process | user `fookin-clipped` |
| Graceful stop | `TimeoutStopSec=120`, workers stopped in lifespan |
| Resource caps | MemoryMax / CPUQuota (systemd); mem_limit (compose) |
| SQLite single-writer | one uvicorn process; internal worker pool |

### Firewall
Only expose port `8741` to trusted hosts (or put behind nginx/Caddy with TLS).

### Reverse proxy (optional)
```nginx
location / {
  proxy_pass http://127.0.0.1:8741;
  proxy_set_header Host $host;
  proxy_read_timeout 3600s;  # long video jobs
}
```

### Backups
```bash
# SQLite + artifacts
tar czf aether-backup-$(date +%F).tgz \
  /opt/fookin-clipped/fookin-clipped.db \
  /opt/fookin-clipped/output \
  /opt/fookin-clipped/jobs
```

---

## Voice on Linux
`VOICE_ENGINE=edge` (default in install `.env`) uses edge-tts neural voices.  
Windows SAPI is auto-selected only on Windows.

## Updates
```bash
sudo systemctl stop fookin-clipped
sudo rsync -a --exclude .venv --exclude jobs --exclude output ./ /opt/fookin-clipped/
sudo -u fookin-clipped /opt/fookin-clipped/.venv/bin/pip install -r /opt/fookin-clipped/requirements.txt
sudo systemctl start fookin-clipped
```
