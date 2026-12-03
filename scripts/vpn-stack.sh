#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
docker compose config --quiet
mkdir -p gluetun delugevpn/config
chmod +x scripts/custom-services/vpn-guard/run
case "${1:-start}" in
    start) docker compose up -d gluetun deluge ;;
    stop) docker compose stop deluge gluetun ;;
    restart)
        docker compose stop deluge
        docker compose up -d --force-recreate gluetun deluge
        ;;
    update)
        docker compose pull gluetun deluge
        docker compose stop deluge
        docker compose up -d --force-recreate gluetun deluge
        ;;
    *) echo "Usage: $0 {start|stop|restart|update}" >&2; exit 2 ;;
esac
