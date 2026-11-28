#!/usr/bin/env bash
# Prepara a VPS (Ubuntu 24.04) para o vídeo diário. Rode como root dentro do repositório clonado.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

apt-get update -qq
apt-get install -y -qq git curl ffmpeg espeak-ng libsndfile1 \
  libnss3 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdrm2 libxkbcommon0 libxcomposite1 \
  libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libpango-1.0-0 libcairo2 fonts-noto-color-emoji

command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
if ! command -v node >/dev/null || [ "$(node -v | cut -c2- | cut -d. -f1)" -lt 20 ]; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
  apt-get install -y -qq nodejs
fi

cd "$ROOT/pipeline" && ~/.local/bin/uv sync --extra low_cost --extra youtube --extra free
cd "$ROOT/renderer" && npm install --no-audit --no-fund

install -m 644 "$ROOT/deploy/systemd/lem-daily.service" /etc/systemd/system/lem-daily.service
install -m 644 "$ROOT/deploy/systemd/lem-daily.timer" /etc/systemd/system/lem-daily.timer
sed -i "s#/root/projetos/books-platform#$ROOT#g" /etc/systemd/system/lem-daily.service
systemctl daemon-reload
systemctl enable --now lem-daily.timer
systemctl list-timers lem-daily.timer --no-pager
echo "Pronto. Falta: .env e .secrets/ (veja docs/05-automacao-diaria.md)."
