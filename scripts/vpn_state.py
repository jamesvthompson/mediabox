"""Small, dependency-free VPN gate shared by startup and the runtime guard."""
import json
import os
import socket
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

HEALTH_URL = "http://127.0.0.1:9999/"
PORT_FILE = Path("/gluetun-state/forwarded_port")
INTERFACE = "tun0"


def vpn_port():
    """Require live health, a real tunnel and a valid forwarded port; stale files fail."""
    socket.if_nametoindex(INTERFACE)
    # Do not let HTTP_PROXY route this loopback health request elsewhere.
    with build_opener(ProxyHandler({})).open(HEALTH_URL, timeout=3) as reply:
        if reply.status != 200:
            raise RuntimeError("VPN health check failed")
    text = PORT_FILE.read_text().strip()
    if not text.isascii() or not text.isdecimal() or not 1 <= int(text) <= 65535:
        raise ValueError("No valid PIA forwarded port")
    return int(text)


def locked_settings(port):
    return {
        "listen_interface": INTERFACE,
        "outgoing_interface": INTERFACE,
        "listen_ports": [port, port],
        "random_port": False,
        "upnp": False,
        "natpmp": False,
        "lsd": False,
        "daemon_port": 58846,
    }


def read_config(path):
    """Deluge stores a version object followed by a separate settings object."""
    source = path.read_text()
    decoder = json.JSONDecoder()
    first, offset = decoder.raw_decode(source.lstrip())
    rest = source.lstrip()[offset:].lstrip()
    if rest:
        settings, end = decoder.raw_decode(rest)
        if rest[end:].strip():
            raise ValueError("Unexpected trailing configuration data")
        version = first
    else:
        version, settings = {"file": 1, "format": 1}, first
    if not isinstance(version, dict) or not isinstance(settings, dict):
        raise ValueError("Invalid Deluge configuration")
    return version, settings


def configure(path, port):
    version, settings = read_config(path)
    settings.update(locked_settings(port))
    settings["allow_remote"] = True
    # Existing torrent paths and all unrelated preferences are preserved.
    tmp = path.with_suffix(".vpn-tmp")
    tmp.write_text(json.dumps(version, indent=2) + "\n" + json.dumps(settings, indent=2))
    os.chmod(tmp, 0o600)
    tmp.replace(path)
