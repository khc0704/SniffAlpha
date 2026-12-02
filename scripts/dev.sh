#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3000}"

for cmd in uv node npm; do
  command -v "$cmd" >/dev/null || { echo "找不到 $cmd，請先依 docs/RUNBOOK.md 安裝。" >&2; exit 1; }
done
node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 20 || (a === 20 && b >= 9) ? 0 : 1)' \
  || { echo "Node.js 需要 20.9 以上，目前是 $(node --version)。" >&2; exit 1; }

[ -d "$ROOT/apps/web/node_modules" ] || (cd "$ROOT/apps/web" && npm ci)

pids=()
stop() {
  trap - INT TERM EXIT
  kill "${pids[@]}" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap stop INT TERM EXIT

(cd "$ROOT/apps/api" && exec uv run sniffalpha serve --port "$API_PORT") &
pids+=($!)
(cd "$ROOT/apps/web" && SNIFFALPHA_API_URL="http://127.0.0.1:$API_PORT" exec node_modules/.bin/next dev --port "$WEB_PORT") &
pids+=($!)

echo "API：http://127.0.0.1:$API_PORT　網頁：http://localhost:$WEB_PORT　（Ctrl-C 同時停止兩者）"
wait -n
