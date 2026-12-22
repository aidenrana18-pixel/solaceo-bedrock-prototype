#!/bin/zsh
set -eu
cd "${0:A:h}"
export SOLACEO_HAZEL_LOCAL=1 SOLACEO_CONVERSATION_POLICY=1 SOLACEO_MOBILE_BIND=127.0.0.1
url=http://127.0.0.1:8765/hazel/
echo "Hazel uses your configured cloud provider. Submitted messages may incur charges. Synthetic preview only."
if ! curl -fsS "$url" 2>/dev/null | grep -q '<title>Solaceo Squirrel</title>'; then
  .venv/bin/python -m app.local_server &
  web_pid=$!
  trap 'exit 0' INT TERM HUP
  trap 'kill "$web_pid" 2>/dev/null || true' EXIT
  for attempt in {1..50}; do
    kill -0 "$web_pid" || exit 1
    if curl -fsS "$url" >/dev/null 2>&1; then break; fi
    sleep 0.2
  done
fi
curl -fsS "$url" >/dev/null
echo "Hazel is ready at $url"
if [[ "${HAZEL_NO_OPEN:-}" != 1 ]]; then open "$url"; fi
if [[ -n "${web_pid:-}" ]]; then wait "$web_pid"; fi
