#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ! -f .env ]]; then
    (umask 077; cp .env.example .env)
    echo 'Created .env. Edit your PIA credentials and paths, then run again.'
    exit 1
fi
docker compose config --quiet
mkdir -p gluetun delugevpn/config
chmod +x scripts/custom-services/vpn-guard/run
# Start only the protected torrent pair by default. Other Mediabox apps are opt-in.
if [[ $# -eq 0 ]]; then
    exec ./scripts/vpn-stack.sh start
fi
exec docker compose "$@"
