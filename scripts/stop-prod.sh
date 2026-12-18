#!/usr/bin/env bash
# DYNAMISM — stop the local production stack started by start-prod.sh.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
run_dir="$root/.run"
quiet=0
if [ "${1:-}" = "--quiet" ]; then quiet=1; fi

for name in web worker api gateway; do
  pid_file="$run_dir/$name.pid"
  [ -f "$pid_file" ] || continue
  pid="$(head -n 1 "$pid_file" 2>/dev/null || true)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 20); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.25
    done
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
    if [ "$quiet" = 0 ]; then echo "Stopped $name PID $pid"; fi
  fi
  rm -f "$pid_file"
done
if [ "$quiet" = 0 ]; then echo "DYNAMISM production stack stopped."; fi
