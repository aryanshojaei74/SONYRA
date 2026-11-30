#!/usr/bin/env bash
# SONYRA - Automatic installer (Ubuntu/Debian)
# Usage: sudo bash install.sh
set -euo pipefail

APP_DIR="/opt/SONYRA"
REPO_URL="https://github.com/aryanshojaei74/SONYRA.git"
SERVICE_NAME="sonyra"

if [[ $EUID -ne 0 ]]; then
  echo "❌ لطفاً با sudo اجرا کنید: sudo bash install.sh"
  exit 1
fi

echo "🎵 نصاب SONYRA"
echo "======================================"

echo "==> [1/6] نصب پیش‌نیازها..."
apt-get update -y >/dev/null
apt-get install -y python3 python3-venv python3-pip git curl >/dev/null

echo "==> [2/6] آماده‌سازی ${APP_DIR}..."
mkdir -p "${APP_DIR}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "${SCRIPT_DIR}/run.py" ]; then
  # اجرا از داخل مخزن کلون‌شده
  cp -r "${SCRIPT_DIR}/run.py" "${SCRIPT_DIR}/sonyra" "${SCRIPT_DIR}/webapp" "${SCRIPT_DIR}/assets" "${SCRIPT_DIR}/requirements.txt" "${APP_DIR}/"
else
  git clone --depth 1 "${REPO_URL}" "${APP_DIR}/src"
  cp -r "${APP_DIR}/src/run.py" "${APP_DIR}/src/sonyra" "${APP_DIR}/src/webapp" "${APP_DIR}/src/assets" "${APP_DIR}/src/requirements.txt" "${APP_DIR}/"
  rm -rf "${APP_DIR}/src"
fi
mkdir -p "${APP_DIR}/data"

echo "==> [3/6] تنظیمات (توکن ذخیره می‌شود در ${APP_DIR}/.env)"
read -rp "توکن ربات تلگرام (از BotFather): " BOT_TOKEN
read -rp "آیدی عددی ادمین‌ها، با کاما (مثلاً 123456789): " ADMIN_IDS
read -rp "آدرس HTTPS مینی‌اپ (مثلاً https://music.yourdomain.com): " WEBAPP_URL

cat > "${APP_DIR}/.env" <<EOF
BOT_TOKEN=${BOT_TOKEN}
ADMIN_IDS=${ADMIN_IDS}
WEBAPP_URL=${WEBAPP_URL}
PORT=8080
DB_PATH=${APP_DIR}/data/sonyra.db
EOF
chmod 600 "${APP_DIR}/.env"

echo "==> [4/6] نصب وابستگی‌های Python..."
python3 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/pip" install --upgrade pip >/dev/null
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" >/dev/null

echo "==> [5/6] ساخت سرویس systemd..."
cat > "/etc/systemd/system/${SERVICE_NAME}.service" <<EOF
[Unit]
Description=SONYRA Music Bot & Mini App
After=network.target

[Service]
Type=simple
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/.venv/bin/python run.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

echo "==> [6/6] وضعیت سرویس:"
sleep 2
systemctl --no-pager status "${SERVICE_NAME}" || true

echo ""
echo "✅ SONYRA نصب شد!"
echo "──────────────────────────────────────"
echo "• لاگ زنده:      journalctl -u ${SERVICE_NAME} -f"
echo "• ری‌استارت:     systemctl restart ${SERVICE_NAME}"
echo "• توقف:          systemctl stop ${SERVICE_NAME}"
echo "• توکن/تنظیمات:  nano ${APP_DIR}/.env && systemctl restart ${SERVICE_NAME}"
echo ""
echo "⚠️ یادت نره: مینی‌اپ باید HTTPS داشته باشد (README بخش Caddy را ببین)."
echo "⚠️ در BotFather آدرس مینی‌اپ را در Menu Button تنظیم کن."
