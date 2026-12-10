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
apt-get install -y git python3 python3-venv python3-pip sudo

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
  if [[ -f /var/lib/radio-metadata/app.env ]]; then
    cp /var/lib/radio-metadata/app.env .env
  else
    cp .env.example .env
  fi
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
ExecStart=/bin/sh -c 'exec ${APP_DIR}/.venv/bin/uvicorn app.main:app --host "\$APP_HOST" --port "\$APP_PORT"'
Restart=on-failure
RestartSec=5
NoNewPrivileges=false
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
ReadWritePaths=${APP_DIR} /var/lib/radio-metadata

[Install]
WantedBy=multi-user.target
EOF

chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"

# Install a root-owned updater with a narrowly scoped sudo permission.
cat >/usr/local/sbin/radio-metadata-update <<'UPDATER'
#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR="/opt/radio-metadata"
APP_USER="radiometa"
STATUS="/var/lib/radio-metadata/update-status.json"
write_status() {
  printf '{"state":"%s","message":"%s","updated_at":"%s"}\n' "$1" "$2" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >"$STATUS"
  chmod 644 "$STATUS"
  chown root:"$APP_USER" "$STATUS"
}
if [[ "${EUID}" -ne 0 ]]; then exit 1; fi
if [[ ! -d "$APP_DIR/.git" ]] || [[ "$(git -C "$APP_DIR" remote get-url origin)" != "https://github.com/913AycltFM/radio-metadata.git" ]]; then
  write_status failed "Installation repository validation failed."
  exit 1
fi
OLD_COMMIT="$(git -C "$APP_DIR" rev-parse HEAD)"
write_status running "Downloading the latest Radio Metadata update."
rollback() {
  local code=$?
  if [[ "$code" -ne 0 ]]; then
    git -C "$APP_DIR" reset --hard "$OLD_COMMIT" || true
    "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt" || true
    write_status failed "Update failed. The previous application version was restored."
    systemctl restart radio-metadata || true
  fi
  exit "$code"
}
trap rollback ERR
git -C "$APP_DIR" fetch --prune origin main
git -C "$APP_DIR" merge --ff-only origin/main
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"
systemctl restart radio-metadata
trap - ERR
write_status success "Radio Metadata was updated successfully."
UPDATER
chown root:root /usr/local/sbin/radio-metadata-update
chmod 750 /usr/local/sbin/radio-metadata-update
printf '%s\\n' 'radiometa ALL=(root) NOPASSWD: /usr/local/sbin/radio-metadata-update' >/etc/sudoers.d/radio-metadata-update
chmod 440 /etc/sudoers.d/radio-metadata-update
visudo -cf /etc/sudoers.d/radio-metadata-update
chown "${APP_USER}:${APP_USER}" /var/lib/radio-metadata
chmod 750 /var/lib/radio-metadata

systemctl daemon-reload
systemctl enable --now radio-metadata

echo
echo "Radio Metadata installed."
echo "Status: sudo systemctl status radio-metadata"
echo "Logs:   sudo journalctl -u radio-metadata -f"
echo "URL:    http://<server-ip>:${APP_PORT:-8000}"
