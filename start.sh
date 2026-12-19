#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found. Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "Starting mroute at http://localhost:8000"
exec uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
