#!/usr/bin/env bash
set -euo pipefail

mkdir -p /log /conf
touch /conf/aria2.session

RPCPORT="${RPCPORT:-6800}"
if ! [[ "$RPCPORT" =~ ^[0-9]+$ ]] || [ "$RPCPORT" -lt 1 ] || [ "$RPCPORT" -gt 65535 ]; then
  echo "Error: RPCPORT must be an integer between 1 and 65535 (got '${RPCPORT}')." >&2
  exit 1
fi

if [ "${RPCSECRET:-}" = "TEST123" ]; then
  echo "Error: RPCSECRET='TEST123' is an insecure default and is rejected." >&2
  echo "Set a strong RPCSECRET in .env or leave RPCSECRET empty to auto-generate one." >&2
  exit 1
fi

if [ -z "${RPCSECRET:-}" ]; then
  RPCSECRET="$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
  echo "========================================================================"
  echo "Generated random RPCSECRET for this session: ${RPCSECRET}"
  echo "Set RPCSECRET in .env to persist a custom secret across restarts."
  echo "========================================================================"
fi

TORSERVNUM="${TORSERVNUM:-50}"
echo "Generating V2Ray config based on TORSERVNUM=${TORSERVNUM}..."

if ! [[ "$TORSERVNUM" =~ ^[1-9][0-9]*$ ]] || [ "$TORSERVNUM" -gt 254 ]; then
  echo "Error: TORSERVNUM must be an integer between 1 and 254 (got '${TORSERVNUM}')." >&2
  echo "Example: export TORSERVNUM=50" >&2
  exit 1
fi

# Generate V2Ray config with TORSERVNUM distinct loopback sendThrough addresses
{
  cat <<EOF
{
  "log": {
    "access": "/log/v2ray_access.log",
    "error": "/log/v2ray_error.log",
    "loglevel": "debug"
  },
  "inbounds": [
    {
      "port": 16001,
      "listen": "127.0.0.1",
      "protocol": "http",
      "sniffing": {
        "enabled": true,
        "destOverride": [
          "http",
          "tls"
        ]
      }
    }
  ],
  "outbounds": [
EOF

  for ((i=1; i<=TORSERVNUM; i++)); do
    printf "    {\n"
    printf "      \"protocol\": \"socks\",\n"
    printf "      \"sendThrough\": \"127.0.0.%s\",\n" "$i"
    printf "      \"tag\": \"tor-%s\",\n" "$i"
    printf "      \"settings\": {\n"
    printf "        \"servers\": [\n"
    printf "          {\n"
    printf "            \"address\": \"127.0.0.1\",\n"
    printf "            \"port\": 9050\n"
    printf "          }\n"
    printf "        ]\n"
    printf "      }\n"
    printf "    }"

    if [ "$i" -lt "$TORSERVNUM" ]; then
      printf ",\n"
    else
      printf "\n"
    fi
  done

  cat <<EOF
  ],
  "routing": {
    "rules": [
      {
        "type": "field",
        "network": "tcp",
        "balancerTag": "balancer"
      }
    ],
    "balancers": [
      {
        "tag": "balancer",
        "selector": [
          "tor-"
        ],
        "strategy": {
          "type": "random"
        }
      }
    ]
  }
}
EOF
} > /conf/config.json

echo "V2Ray config generated at /conf/config.json"

if [ "${GETTORUA:-false}" = "true" ]; then
  echo "Getting latest Tor Browser User-Agent..."
  if ! python3 /run/get_tor_ua.py >> /log/get_tor_ua.log 2>&1; then
    echo "Warning: get_tor_ua.py script exited with an error. Check /log/get_tor_ua.log" >&2
  fi
fi

TOR_PID=""
V2RAY_PID=""
ARIA2_PID=""

cleanup() {
  local pids=()
  for pid in "${ARIA2_PID}" "${V2RAY_PID}" "${TOR_PID}"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      pids+=("$pid")
    fi
  done
  if [ "${#pids[@]}" -gt 0 ]; then
    kill -TERM "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
  fi
}

# shellcheck disable=SC2329
handle_signal() {
  echo "Received shutdown signal; stopping aria2c, v2ray, and tor..."
  cleanup
  exit 0
}

trap handle_signal SIGTERM SIGINT

if python3 /home/creatorrc/creatorrc.py --speetor >> /log/creatorrc.log 2>&1; then
  mv -f tor_config.txt /conf/torrc
  tor --ControlPort 9051 -f /conf/torrc >> /log/tor.log 2>&1 &
  TOR_PID=$!
else
  echo "Warning: creatorrc.py failed; starting tor with default configuration. Check /log/creatorrc.log" >&2
  tor --ControlPort 9051 >> /log/tor.log 2>&1 &
  TOR_PID=$!
fi

v2ray run -c /conf/config.json &
V2RAY_PID=$!

TOR_BOOTSTRAP_TIMEOUT="${TOR_BOOTSTRAP_TIMEOUT:-180}"
if ! [[ "$TOR_BOOTSTRAP_TIMEOUT" =~ ^[1-9][0-9]*$ ]]; then
  echo "Error: TOR_BOOTSTRAP_TIMEOUT must be a positive integer." >&2
  cleanup
  exit 1
fi

SECONDS=0
echo "Waiting for Tor to bootstrap on port 9050 (timeout: ${TOR_BOOTSTRAP_TIMEOUT}s)..."
while ! curl --socks5-hostname 127.0.0.1:9050 -s -m 5 https://check.torproject.org/api/ip > /dev/null 2>&1; do
  if ! kill -0 "$TOR_PID" 2>/dev/null; then
    echo "Error: tor exited before bootstrapping. Check /log/tor.log" >&2
    cleanup
    exit 1
  fi
  if ! kill -0 "$V2RAY_PID" 2>/dev/null; then
    echo "Error: v2ray exited unexpectedly. Check /log/v2ray_error.log" >&2
    cleanup
    exit 1
  fi
  if [ "$SECONDS" -ge "$TOR_BOOTSTRAP_TIMEOUT" ]; then
    echo "Error: Tor did not bootstrap within ${TOR_BOOTSTRAP_TIMEOUT}s. Check /log/tor.log" >&2
    cleanup
    exit 1
  fi
  sleep 2
done
echo "Tor is ready! Starting aria2..."

ARIA2_ARGS=(
  --conf-path=/conf/aria2.conf
  --log=/log/aria2_log.txt
  --rpc-listen-port="${RPCPORT}"
  --rpc-secret="${RPCSECRET:-}"
  --no-want-digest-header=true
  --header="Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
  --async-dns=false
)

# If there are any .txt files in /conf, use aria2c -i to read URLs.
# If multiple .txt files exist, concatenate them into a single temp input file.
shopt -s nullglob
txt_files=(/conf/*.txt)
if [ ${#txt_files[@]} -gt 0 ]; then
  if [ ${#txt_files[@]} -eq 1 ]; then
    INPUT_FILE="${txt_files[0]}"
  else
    INPUT_FILE="/conf/aria2_input_from_conf.txt"
    cat "${txt_files[@]}" > "$INPUT_FILE"
  fi
  echo "Found ${#txt_files[@]} .txt file(s) in /conf; starting aria2c with -i ${INPUT_FILE}"
  aria2c "${ARIA2_ARGS[@]}" -i "${INPUT_FILE}" &
  ARIA2_PID=$!
else
  aria2c "${ARIA2_ARGS[@]}" &
  ARIA2_PID=$!
fi

set +e
wait -n "$TOR_PID" "$V2RAY_PID" "$ARIA2_PID"
exit_code=$?
set -e

echo "A managed process exited (status ${exit_code}); shutting down remaining processes..." >&2
cleanup
if [ "$exit_code" -eq 0 ]; then
  exit 1
fi
exit "$exit_code"
