# Migrate and verify on the target host

This branch is a repository change, not an automatic migration of an existing
server. Keep your currently working deployment until this procedure passes.
Use a separate checkout for preparation; never launch the whole upstream stack
over an existing installation without reviewing all services and configuration.

## Preserve data and client settings

1. Stop the old `delugevpn` container cleanly. Temporarily stop automated imports
   in Sonarr/Radarr/Lidarr during the cutover. Never run two daemons sharing state.
2. Make a timestamped copy of `delugevpn/config`, `.env` and your current Compose
   file while the daemon is stopped. Record the old Docker image ID and tag.
   The backup contains credentials: store it privately outside the repository.
3. Point this checkout's `delugevpn/config` at a copy of the stopped configuration.
   Set `DLDIR` to the existing downloads directory. Preserve original permissions
   and use its UID/GID. Both `/data` and `/downloads` map to that same directory;
   existing `/data/incomplete` and `/data/completed` paths remain valid.
4. Transfer PIA credentials into the private `.env`. Select a Gluetun region such
   as `CA Toronto`. Bundled `ovpn/` files are legacy upstream assets and unused.
5. The old container name must be free before this Compose project creates its
   `delugevpn` container. Remove only the stopped old container after saving the
   backup/image details; do not remove bind-mounted configuration/download data.
6. Start `./scripts/vpn-stack.sh start`. Inspect `docker compose logs gluetun deluge`.
   Verify the tunnel, successful forwarded-port assignment, guard readiness,
   loaded torrents and the Deluge web UI before restoring imports.

The startup gate deliberately refuses to repair a corrupt Deluge config by
replacing it with defaults. Restore the saved config if it waits for that reason.

## Live acceptance test (briefly interrupts this torrent pair)

Run this on the new pair **before** restoring imports. It checks network access
using small TCP connections and HTTP, not torrent content.

1. With Gluetun healthy, verify both services share a network namespace:

   ```bash
   docker inspect --format '{{.HostConfig.NetworkMode}}' delugevpn
   docker compose exec deluge /lsiopy/bin/python3 -c 'import urllib.request; print(urllib.request.urlopen("https://api.ipify.org", timeout=10).read().decode())'
   ```

   The mode must reference the Gluetun container ID. Compare the public IP with
   Gluetun's VPN IP in its log, independently confirming it is not your ISP IP.
   Check Deluge preferences: incoming/outgoing interfaces `tun0`, UPnP/NAT-PMP
   disabled, incoming port matching `/gluetun/forwarded_port`.

2. Freeze the VPN process container to simulate a stalled tunnel. The independent
   Deluge guard must pause the session after its health request times out:

   ```bash
   docker pause gluetun
   # Wait at least 15 seconds.
   docker compose exec deluge /lsiopy/bin/python3 /opt/vpn-guard/probe_blocked.py
   docker compose logs --tail 20 deluge
   docker unpause gluetun
   ```

   The probe must report blocked IPv4/IPv6 egress, and the log should show a paused
   session. Always unpause Gluetun afterward, including if the probe fails.
   Confirm a healthy tunnel, correct port and guard recovery before proceeding.

3. Stop Gluetun while leaving Deluge running, then rerun the egress probe:

   ```bash
   docker compose stop gluetun
   docker compose exec deluge /lsiopy/bin/python3 /opt/vpn-guard/probe_blocked.py
   ./scripts/vpn-stack.sh restart
   ```

   No direct public egress should succeed. If a probe succeeds, stop Deluge and
   investigate rather than restoring imports. Finally verify web UI, port and
   public VPN IP again. The tests are point-in-time checks, not a guarantee
   against future configuration changes or a compromised host administrator.

## Rollback

Stop the new pair. Restore the saved configuration and old Compose/image in the
original project, then start only its old Deluge service. Do not delete or move
downloads. The migration is complete only after the new live checks pass.
