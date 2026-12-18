#!/usr/bin/env bash
# DYNAMISM — print component health. Exit 0 only when the application is available.
set -euo pipefail
body="$(curl -fsS --max-time 10 http://127.0.0.1:8000/api/v1/health)" || {
  echo "API is not reachable at http://127.0.0.1:8000"; exit 1;
}
python - "$body" <<'PY'
import json, sys
health = json.loads(sys.argv[1])
print(f"Application: {health['application']} ({health['status']})")
for name, component in health["components"].items():
    print(f"  {name:<12} {component['status']:<12} {component['detail']}")
raise SystemExit(0 if health["application"] == "available" else 1)
PY
