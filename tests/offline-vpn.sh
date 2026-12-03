#!/usr/bin/env bash
# Isolated CI project. Never point this script at an existing deployment.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo 'CI only; refusing to touch a live stack' >&2; exit 2; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export COMPOSE_PROJECT_NAME=mediabox-vpn-ci
export IP_ADDRESS=127.0.0.1
compose=(docker compose -f docker-compose.yml -f tests/compose.offline-vpn.yml)
cleanup() {
    result=$?
    if [[ $result -ne 0 ]]; then
        "${compose[@]}" logs --tail 100 gluetun || true
        docker logs --tail 40 mediabox-vpn-gate-ci || true
    fi
    docker rm -f mediabox-vpn-gate-ci >/dev/null 2>&1 || true
    "${compose[@]}" down --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT
mkdir -p gluetun delugevpn/config
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=offline-vpn-ci \
    -keyout gluetun/ci.key -out gluetun/ci.crt >/dev/null 2>&1
cat >gluetun/ci.ovpn <<'EOF'
client
dev tun
proto udp
remote 203.0.113.1 1198
nobind
connect-timeout 5
ca /gluetun/ci.crt
remote-cert-tls server
EOF
"${compose[@]}" up -d gluetun
sleep 15
# --no-deps deliberately bypasses Compose's healthy-start dependency.
# The entrypoint must still refuse to launch the daemon on its own.
"${compose[@]}" run -d --no-deps --name mediabox-vpn-gate-ci deluge
sleep 10
docker exec mediabox-vpn-gate-ci /lsiopy/bin/python3 /opt/vpn-guard/probe_blocked.py
if docker exec mediabox-vpn-gate-ci pgrep -x deluged; then
    echo 'FAIL: daemon started with no working VPN' >&2
    exit 1
fi
docker logs mediabox-vpn-gate-ci 2>&1 | grep -q 'Deluge held offline'
# The consumer retains the shared namespace even when its VPN container stops.
"${compose[@]}" stop gluetun
docker exec mediabox-vpn-gate-ci /lsiopy/bin/python3 /opt/vpn-guard/probe_blocked.py
echo 'PASS: startup gate and stopped-VPN egress checks'
