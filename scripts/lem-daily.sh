#!/usr/bin/env bash
# Vídeo do dia de ponta a ponta (chamado pelo timer do systemd na VPS ou à mão).
# Uso: scripts/lem-daily.sh [--book "Nome do livro"]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p logs
LOG="logs/daily-$(date +%F).log"

{
  echo "=== $(date -Is) lem daily ==="
  # pega correções de código da main sem mexer nos projetos gerados (projects/<slug>/ fica fora do git)
  git pull --ff-only --quiet || echo "aviso: git pull falhou, seguindo com o código atual"
  cd pipeline
  uv sync --quiet --extra low_cost --extra youtube --extra free
  (cd ../renderer && npm install --no-audit --no-fund --silent)
  uv run lem daily "$@"
} 2>&1 | tee -a "$LOG"
exit "${PIPESTATUS[0]}"
