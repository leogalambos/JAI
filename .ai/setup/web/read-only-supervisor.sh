#!/usr/bin/env bash
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# Supervise the approved local listener and its dedicated OpenAI tunnel.
# Invoked by the read-only-chatgpt start command with validated local paths.
# Logs to a fresh owner-only directory and stops the pair on failure or expiry.
set -euo pipefail
umask 077
log_dir=$(mktemp -d "$JAI_RUN/logs.XXXXXXXX")
printf 'JAI service logs: %s\n' "$log_dir"
deadline=$("$JAI_PYTHON" -B -P -s -c 'import json,sys; print(json.load(open(sys.argv[1]))["probe_until"])' "$JAI_CONFIG")
remaining() { printf '%s\n' "$((deadline - $(date -u +%s)))"; }
daemon_pid= tunnel_pid=
stop_pair() {
  for pid in "$tunnel_pid" "$daemon_pid"; do
    if [[ -n "$pid" ]]; then kill -TERM "$pid" 2>/dev/null || true; fi
  done
  wait || true
}
trap stop_pair EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
seconds=$(remaining)
(( seconds > 0 ))

timeout --kill-after=20s "${seconds}s" "$JAI_PYTHON" -B -P -s -m mcp_b0.read_probe \
  serve --config "$JAI_CONFIG" > "$log_dir/daemon.log" 2>&1 &
daemon_pid=$!
discover() {
  curl -fsS --noproxy '*' --max-time 2 --cacert "$JAI_TLS/ca.pem" \
    --cert "$JAI_TLS/adapter.pem" --key "$JAI_TLS/adapter.key" \
    -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
    --data-binary '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' \
    "$JAI_RESOURCE"
}
startup=$(( $(date -u +%s) + 15 ))
until discover > "$log_dir/discovery.json" 2>/dev/null; do
  kill -0 "$daemon_pid"
  (( $(remaining) > 0 && $(date -u +%s) < startup ))
  sleep 1
done
"$JAI_PYTHON" -B -P -s - "$log_dir/discovery.json" "$log_dir/daemon.log" "$JAI_BOUNDARY" <<'PY'
import json
import sys
from mcp_b0.registry import tool_matrix
with open(sys.argv[1]) as stream:
  tools = json.load(stream)["result"]["tools"]
with open(sys.argv[2]) as stream:
  boundary = json.loads(stream.readline())
if boundary.get("boundary_sha256") != sys.argv[3]:
  raise SystemExit("Serving listener differs from the approved boundary")
expected = {
    name for name, row in tool_matrix()["operations"].items()
    if row["profiles"]["B-read"] == "offline-handler" and row["effect"] == "read"
    and "tool" in row
}
if len(tools) != len(expected) or {tool["name"] for tool in tools} != expected:
  raise SystemExit("Unexpected read-only tool inventory")
PY
kill -0 "$daemon_pid"
seconds=$(remaining)
(( seconds > 0 ))
timeout --kill-after=20s "${seconds}s" "$JAI_TUNNEL_CLIENT" run \
  --config "$JAI_RUN/tunnel.json" > "$log_dir/tunnel.log" 2>&1 &
tunnel_pid=$!
health() {
  curl -fsS --noproxy '*' --max-time 2 --unix-socket "$JAI_RUN/health.sock" "http://localhost$1"
}
ready() {
  health /readyz >/dev/null &&
    health /health/control-plane | "$JAI_PYTHON" -B -P -s -c '
import json, sys
from datetime import datetime, timezone
details = json.load(sys.stdin)["details"]
last = datetime.fromisoformat(details["last_success"].replace("Z", "+00:00"))
age = (datetime.now(timezone.utc) - last).total_seconds()
sys.exit(not (0 <= age < 25 and details["consecutive_failures"] == 0))
'
}
startup_proven() {
  ready &&
    health /health/mcp | "$JAI_PYTHON" -B -P -s -c '
import json, sys
details = json.load(sys.stdin)["details"]
sys.exit(not (details["channel"] == "main" and details["transport"] == "http-streamable"
            and details.get("startup_probe", {}).get("state") == "succeeded"))
' &&
    health /health/oauth | "$JAI_PYTHON" -B -P -s -c '
import json, sys
status = json.load(sys.stdin)
sys.exit(not (status["state"] == "disabled" and status["reason_code"] == "disabled_by_configuration"))
'
}
startup=$(( $(date -u +%s) + 40 ))
until startup_proven 2>/dev/null; do
  kill -0 "$daemon_pid"
  kill -0 "$tunnel_pid"
  (( $(remaining) > 0 && $(date -u +%s) < startup ))
  sleep 1
done
(( $(remaining) > 0 ))
echo 'JAI read-only tunnel is ready'
while (( $(remaining) > 0 )); do
  kill -0 "$daemon_pid"
  kill -0 "$tunnel_pid"
  ready
  sleep 1
done
