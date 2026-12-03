# Mediabox: Deluge + Gluetun

A fresh branch of [tom472/mediabox](https://github.com/tom472/mediabox), using
published LinuxServer Deluge and Gluetun images with PIA. No custom image build
or abandoned Binhex VPN image is required. The upstream media services remain
available in `docker-compose.yml`; this branch replaces the torrent/VPN pair.

## How traffic is protected

* Deluge has `network_mode: service:gluetun`, with no independent network or
  published ports. Management ports are published by Gluetun on your chosen LAN IP.
* Gluetun's firewall is explicitly enabled. No outbound LAN/private-subnet
  exceptions are configured, and IPv6 is disabled in the shared namespace.
* Before **any** LinuxServer initialization or daemon startup, the entrypoint
  requires a live healthy Gluetun, `tun0`, and a valid PIA forwarded port. A stale
  port file alone cannot start Deluge. Errors leave it waiting offline.
* Deluge's incoming and outgoing torrent sockets bind to `tun0`; UPnP, NAT-PMP
  and LAN peer discovery are disabled. Its DNS points to Gluetun on loopback.
* A supervised guard checks VPN health and forwarded-port changes every five
  seconds, keeps the interface settings enforced, and pauses the whole torrent
  session when unhealthy. It resumes only a session paused by that guard.
  Firewall and interface binding provide the immediate traffic barrier; polling
  is an additional response, not the kill switch itself.

These controls cover ordinary tunnel drops, startup failure and reboots. They
do not protect against a host administrator deliberately changing the firewall,
network namespace, images or mounted scripts. Run the live acceptance checks
below on your actual Docker host before moving active torrents.

## Start a fresh installation

Requires Linux, Docker Engine, Docker Compose v2.20+ and `/dev/net/tun`.

```bash
git clone --branch gluetun-deluge-killswitch https://github.com/jamesvthompson/mediabox.git
cd mediabox
cp .env.example .env
chmod 600 .env
# Edit .env: LAN IP, paths, UID/GID, PIA username/password and PIA_REGION.
chmod +x mediabox.sh change_vpn.sh scripts/vpn-stack.sh scripts/custom-services/vpn-guard/run
./mediabox.sh
```

The default command starts only Gluetun and protected Deluge. To start another
upstream media service, use e.g. `./mediabox.sh up -d sonarr radarr plex` after
reviewing its paths and ports. A bare `docker compose up -d` starts the entire
upstream collection, including optional legacy applications; use named services.

Open `http://YOUR_LAN_IP:8112`. Change Deluge's initial web password immediately.
Sonarr/Radarr/Lidarr use that same LAN IP and port 8112. Daemon RPC is available
on LAN port 58846 for clients configured in `/config/auth`.

Gluetun selects a port-forwarding-capable server by region rather than a copied
OVPN hostname. The guard updates Deluge's actual incoming port automatically;
do not publish a fixed torrent port or forward it on your router.

## Existing Binhex installation

See [migration and live acceptance checks](docs/MIGRATION.md). Preserve the old
configuration and image until those checks pass. This branch retains
`./delugevpn/config:/config` and the old `${DLDIR}:/data` path; `/downloads` is an
additional alias to the same host directory for LinuxServer's defaults.
Do not run both daemons against the same configuration or torrent files.

## Updating and changing region

```bash
./scripts/vpn-stack.sh update
./change_vpn.sh 'CA Toronto'
```

Update/recreate this pair together. Independent Watchtower updates are disabled
for these two containers because Gluetun recreation replaces the namespace.
Other upstream services retain their original update policy. `GLUETUN_IMAGE`
defaults to major version 3 because the forwarded-port file is a v3 API; review
the guard before a future v4 upgrade. Image digests can be placed in `.env` for
repeatable deployments. These are published images, not local builds.

## Verification

```bash
python3 -m unittest discover -s tests -v
docker compose config --format json > /tmp/mediabox-compose.json
COMPOSE_MODEL=/tmp/mediabox-compose.json python3 -m unittest discover -s tests -v
```

GitHub Actions also tests a deliberately unreachable OpenVPN endpoint, bypasses
Compose's dependency to check the independent startup gate, and tests egress
after stopping Gluetun. These CI checks use no PIA credentials. They are distinct
from the real-PIA tunnel-loss acceptance test in the migration guide.

Configuration and guard code are versioned here; VPN passwords, app state and
Gluetun session state are gitignored. Never commit your live `.env` or `gluetun/`.

## Sources

* [LinuxServer Deluge](https://docs.linuxserver.io/images/docker-deluge/)
* [Gluetun PIA setup](https://github.com/qdm12/gluetun-wiki/blob/main/setup/providers/private-internet-access.md)
* [Gluetun firewall](https://github.com/qdm12/gluetun-wiki/blob/main/setup/options/firewall.md)
* [Gluetun port forwarding](https://github.com/qdm12/gluetun-wiki/blob/main/setup/advanced/vpn-port-forwarding.md)

Original Mediabox by Tom Morgan and contributors; original license retained in
`License.txt`.
