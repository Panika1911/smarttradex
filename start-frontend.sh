#!/usr/bin/env bash
# SmartTradeX web app (macOS / Linux). Needs Node.js 18+.
set -e
cd "$(dirname "$0")/apps/web"
if ! command -v npm >/dev/null 2>&1; then
  echo "Node.js is not installed. Install Node.js 20 LTS from https://nodejs.org and run again."; exit 1
fi
if [ ! -d node_modules ] || [ package.json -nt node_modules/.package-lock.json ]; then
  echo ">> Installing packages (first run or after an update)"; npm install
fi
[ -f .env.local ] || cp .env.example .env.local
# stop an older copy that is still running (otherwise: "address already in use")
if command -v lsof >/dev/null 2>&1 && lsof -ti tcp:3000 >/dev/null 2>&1; then
  echo ">> Stopping the copy already running on port 3000"; lsof -ti tcp:3000 | xargs kill 2>/dev/null || true; sleep 2
fi
( sleep 12; command -v open >/dev/null && open http://localhost:3000 ) &
echo ">> Website starting: http://localhost:3000  (login: demo@smarttradex.app / Demo@1234)"
npm run dev
