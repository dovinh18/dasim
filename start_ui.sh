#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

pick_port() {
  python -c "import socket,sys
a,b=int(sys.argv[1]),int(sys.argv[2])
for p in range(a,b):
 s=socket.socket()
 try:
  s.bind(('127.0.0.1',p)); s.close(); print(p); break
 except OSError:
  s.close()" "$1" "$2"
}

API_PORT="${DASIM_SERVER_PORT:-$(pick_port 8765 8800)}"
UI_PORT="${DASIM_UI_PORT:-$(pick_port 5173 5200)}"

if ! command -v python >/dev/null 2>&1; then
  echo "[LOI] Khong tim thay python trong PATH."
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[LOI] Khong tim thay npm (Node.js) trong PATH."
  exit 1
fi

if [ ! -d "frontend/node_modules" ]; then
  echo "[DASIM] Dang cai dat thu vien frontend (lan dau)..."
  npm --prefix frontend install
fi

cleanup() {
  echo ""
  echo "[DASIM] Dang dung API va UI..."
  kill "${API_PID:-}" "${UI_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[DASIM] Dang khoi chay API backend tren cong $API_PORT..."
python -X utf8 -m uvicorn server.app:app --host 127.0.0.1 --port "$API_PORT" &
API_PID=$!

echo "[DASIM] Dang khoi chay giao dien web tren cong $UI_PORT..."
VITE_API_PORT="$API_PORT" npm --prefix frontend run dev -- --port "$UI_PORT" &
UI_PID=$!

sleep 3
URL="http://localhost:$UI_PORT"
if command -v cmd.exe >/dev/null 2>&1; then
  cmd.exe /c start "" "$URL" >/dev/null 2>&1 || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
  open "$URL" >/dev/null 2>&1 || true
fi

echo "[DASIM] Giao dien: $URL (nhan Ctrl+C de dung)"
wait
