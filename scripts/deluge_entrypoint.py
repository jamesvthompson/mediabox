#!/usr/bin/env python3
"""Gate /init itself, so a failed custom-init hook cannot start Deluge unsafely."""
import os
import shutil
import time
from pathlib import Path
from vpn_state import configure, vpn_port


def main():
    config = Path("/config/core.conf")
    config.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            port = vpn_port()
            if not config.exists():
                shutil.copyfile("/defaults/core.conf", config)
            configure(config, port)
            print("VPN healthy; torrent sockets bound to tun0; starting Deluge", flush=True)
            os.execv("/init", ["/init"])
        except Exception as exc:
            # Never exit into /init on error, even on a host reboot or stale port file.
            print(f"Deluge held offline: {type(exc).__name__}", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
