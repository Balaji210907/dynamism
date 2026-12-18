#!/usr/bin/env bash
# DYNAMISM — start API, worker and web app. Ctrl+C stops this script; stop the
# background processes it lists.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

if [ -x .venv/Scripts/python.exe ]; then py=".venv/Scripts/python.exe"; else py=".venv/bin/python"; fi
[ -x "$py" ] || { echo "Run ./scripts/setup.sh first."; exit 1; }

export PYTHONPATH=apps/api
export DYNAMISM_REPO_ROOT="$root"

"$py" -m uvicorn dynamism.main:app --host 127.0.0.1 --port 8000 --app-dir apps/api &
api_pid=$!
"$py" -m dynamism.worker &
worker_pid=$!
(cd apps/web && npm run dev) &
web_pid=$!

trap 'kill $api_pid $worker_pid $web_pid 2>/dev/null || true' INT TERM
echo "API http://127.0.0.1:8000/api/docs | Web http://127.0.0.1:3000"
wait
