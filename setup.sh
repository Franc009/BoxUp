#!/bin/bash
# BoxUP deployment script for an Ubuntu 24.04 EC2 instance.
# Usage:  bash setup.sh <s3-bucket-name> [aws-region]
set -e

BUCKET="$1"
REGION="${2:-us-east-1}"
if [ -z "$BUCKET" ]; then
  echo "Usage: bash setup.sh <s3-bucket-name> [aws-region]"
  exit 1
fi
APP_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Installing Python"
sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv python3-pip

echo "==> Creating virtual environment and installing dependencies"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

echo "==> Creating the boxup service (starts automatically on boot)"
sudo tee /etc/systemd/system/boxup.service > /dev/null << SERVICE
[Unit]
Description=BoxUP file sharing (Flask + Gunicorn)
After=network.target

[Service]
User=$USER
WorkingDirectory=$APP_DIR
Environment=BUCKET_NAME=$BUCKET
Environment=AWS_REGION=$REGION
ExecStart=$APP_DIR/venv/bin/gunicorn -w 1 -b 0.0.0.0:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
SERVICE

sudo systemctl daemon-reload
sudo systemctl enable boxup
sudo systemctl restart boxup
sleep 2
sudo systemctl --no-pager status boxup | head -n 5
echo ""
echo "==> Done. Open http://<EC2-public-IP>:5000  (bucket: $BUCKET, region: $REGION)"
