#!/usr/bin/env bash
# DYNAMISM — setup for Git Bash on Windows, Linux and macOS. Safe to re-run.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

command -v python >/dev/null || { echo "Python 3.12+ is required."; exit 1; }
command -v node >/dev/null || { echo "Node.js 20+ is required."; exit 1; }

[ -d .venv ] || python -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip >/dev/null 2>&1 || .venv/bin/python -m pip install --upgrade pip >/dev/null
if [ -x .venv/Scripts/python.exe ]; then
  py=".venv/Scripts/python.exe"
else
  py=".venv/bin/python"
fi
"$py" -m pip install -r apps/api/requirements-dev.txt

(cd apps/web && npm install --no-audit --no-fund)
[ -f .env ] || cp .env.example .env

PYTHONPATH=apps/api "$py" -m alembic -c database/alembic.ini upgrade head

echo "Setup complete. Run ./scripts/dev.sh, then open http://127.0.0.1:3000"
