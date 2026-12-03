#!/usr/bin/env python3
"""Keep Deluge's interface/port in sync, pausing the session on unhealthy VPN."""
from pathlib import Path
from twisted.internet import defer, reactor, task, threads
from deluge.ui.client import client
from vpn_state import locked_settings, vpn_port

paused_by_guard = False
last_message = None


def announce(message):
    global last_message
    if message != last_message:
        print(message, flush=True)
        last_message = message


def credentials():
    for line in Path("/config/auth").read_text().splitlines():
        parts = line.split(":", 2)
        if len(parts) == 3 and parts[0] == "localclient":
            return parts[0], parts[1]
    raise RuntimeError("Waiting for local Deluge RPC credentials")


@defer.inlineCallbacks
def tick():
    global paused_by_guard
    try:
        if not client.connected():
            user, password = credentials()
            yield client.connect("127.0.0.1", 58846, user, password)
        try:
            port = yield threads.deferToThread(vpn_port)
        except Exception:
            yield client.core.pause_session()
            paused_by_guard = True
            announce("VPN unavailable: Deluge session paused")
            return
        desired = locked_settings(port)
        actual = yield client.core.get_config()
        if isinstance(actual.get("listen_ports"), tuple):
            actual["listen_ports"] = list(actual["listen_ports"])
        if any(actual.get(key) != value for key, value in desired.items()):
            yield client.core.set_config(desired)
        if paused_by_guard:
            yield client.core.resume_session()
            paused_by_guard = False
        announce(f"VPN healthy: Deluge bound to tun0, incoming port {port}")
    except Exception:
        # Never print auth material. Firewall and socket binding remain the primary block.
        announce("VPN guard waiting for Deluge RPC; firewall protection remains enabled")


if __name__ == "__main__":
    task.LoopingCall(tick).start(5)
    reactor.run()
