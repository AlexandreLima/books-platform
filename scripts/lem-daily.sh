#!/usr/bin/env bash
# Vídeo do dia de ponta a ponta rodando no seu computador (o agendado roda no GitHub Actions).
# Uso: scripts/lem-daily.sh [--book "Nome do livro"]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p logs
LOG="logs/daily-$(date +%F).log"

{
  echo "=== $(date -Is) lem daily ==="
  cd pipeline
  uv sync --quiet --extra low_cost --extra youtube --extra free
  (cd ../renderer && npm install --no-audit --no-fund --silent)
  uv run lem daily "$@"
} 2>&1 | tee -a "$LOG"
exit "${PIPESTATUS[0]}"
