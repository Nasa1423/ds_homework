#!/bin/bash
set -euo pipefail

cd /data

python3 /app/application.py &
APP_PID=$!

python3 /app/webserver.py &
WEB_PID=$!

trap 'kill "$APP_PID" "$WEB_PID" 2>/dev/null || true' TERM INT

# Stop the container if either process dies.
wait -n "$APP_PID" "$WEB_PID"
