"""Starts WORLDVIEW listening on both IPv4 and IPv6 (so 127.0.0.1, localhost, your Wi-Fi address and
Medhaanshs-MacBook-Air.local all work). Usage: python serve.py   (PORT env var overrides 8000)."""
import os
import socket

import uvicorn

PORT = int(os.environ.get("PORT", "8000"))


def listener(family, host):
    s = socket.socket(family, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if family == socket.AF_INET6:
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)   # keep the two stacks separate
    s.bind((host, PORT))
    s.listen(512)
    s.set_inheritable(True)
    return s


if __name__ == "__main__":
    socks = [listener(socket.AF_INET, "0.0.0.0")]
    try:
        socks.append(listener(socket.AF_INET6, "::"))
    except OSError:
        pass  # IPv6 unavailable: IPv4 only is fine
    config = uvicorn.Config("server.main:app", log_level="info", proxy_headers=True, forwarded_allow_ips="*")
    uvicorn.Server(config).run(sockets=socks)
