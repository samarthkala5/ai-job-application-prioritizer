#!/bin/sh
# Start one UI.
#   UI=streamlit (default)   http://127.0.0.1:8501
#   UI=react                 http://127.0.0.1:4100  (needs `make build` first)
# PRIORITIZER_FEED=snapshot ranks the saved snapshot without calling job boards.
set -eu
cd "$(dirname "$0")/../.."

if [ -z "${PYTHON:-}" ]; then
  if [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python; else PYTHON=python; fi
fi

case "${UI:-streamlit}" in
streamlit)
  exec "$PYTHON" -m streamlit run frontend/app.py \
    --server.address="${HOST:-127.0.0.1}" --server.port="${PORT:-8501}"
  ;;
react)
  for built in services/bff/dist/server.js frontend-react/dist/index.html; do
    if [ ! -f "$built" ]; then
      echo "Missing $built. Run: make build" >&2
      exit 1
    fi
  done
  API_PORT="${API_PORT:-4101}"
  API_HOST=127.0.0.1 API_PORT="$API_PORT" "$PYTHON" -m api.main &
  api=$!
  API_URL="http://127.0.0.1:$API_PORT" node services/bff/dist/server.js &
  bff=$!
  trap 'kill "$api" "$bff" 2>/dev/null || true' EXIT
  trap 'exit 0' INT TERM
  # Stop both when either one dies, so a container gets restarted.
  while kill -0 "$api" 2>/dev/null && kill -0 "$bff" 2>/dev/null; do
    sleep 2
  done
  exit 1
  ;;
*)
  echo "UI must be streamlit or react" >&2
  exit 2
  ;;
esac
