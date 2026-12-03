#!/usr/bin/env python3
"""Non-torrent egress probe: returns failure if ANY direct public TCP dial works."""
import socket
import sys

opened = []
for host, port in [('1.1.1.1', 443), ('9.9.9.9', 443), ('2606:4700:4700::1111', 443)]:
    try:
        with socket.create_connection((host, port), timeout=3):
            opened.append((host, port))
    except OSError:
        pass
if opened:
    print('FAIL: egress succeeded with VPN unavailable:', opened)
    sys.exit(1)
print('PASS: public IPv4/IPv6 TCP attempts blocked')
