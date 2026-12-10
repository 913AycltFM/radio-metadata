#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/radio-metadata"
APP_USER="radiometa"
REPO_URL="https://github.com/913AycltFM/radio-metadata.git"
BRANCH="${1:-main}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo bash install.sh [branch]"
  exit 1
fi

apt-get update
apt-get install -y git python3 python3-venv python3-pip

if ! id "${APP_USER}" >/dev/null 2>&1; then
  useradd --system --home-dir "${APP_DIR}" --create-home --shell /usr/sbin/nologin "${APP_USER}"
fi

if [[ -d "${APP_DIR}/.git" ]]; then
  git -C "${APP_DIR}" fetch origin
  git -C "${APP_DIR}" checkout "${BRANCH}"
  git -C "${APP_DIR}" pull --ff-only origin "${BRANCH}"
else
  install -d -o "${APP_USER}" -g "${APP_USER}" "${APP_DIR}"
  git clone --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
fi

cd "${APP_DIR}"
if [[ ! -f .env ]]; then
  cp .env.example .env
fi

install -d -o "${APP_USER}" -g "${APP_USER}" /var/lib/radio-metadata
chown "${APP_USER}:${APP_USER}" .env
chmod 640 .env

python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

cat >/etc/systemd/system/radio-metadata.service <<EOF
[Unit]
Description=Radio Metadata
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${APP_USER}
Group=${APP_USER}
WorkingDirectory=${APP_DIR}
EnvironmentFile=${APP_DIR}/.env
ExecStart=/bin/sh -c 'exec ${APP_DIR}/.venv/bin/uvicorn app.main:app --host "\$\$APP_HOST" --port "\$\$APP_PORT"'
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
ReadWritePaths=${APP_DIR} /var/lib/radio-metadata

[Install]
WantedBy=multi-user.target
EOF

chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"
systemctl daemon-reload
systemctl enable --now radio-metadata

echo
echo "Radio Metadata installed."
echo "Status: sudo systemctl status radio-metadata"
echo "Logs:   sudo journalctl -u radio-metadata -f"
echo "URL:    http://<server-ip>:${APP_PORT:-8000}"
