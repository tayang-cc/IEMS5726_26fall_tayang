"""Acceptance-only server with external Python socket connections blocked.

This tests offline operation inside this Python process, not OS-wide networking.
It does not change the normal local server or the frozen evaluation runtime.
"""
import argparse
from datetime import datetime, timezone
import ipaddress
import socket
import threading

from source_code.common import write_json


def serve(report, port=8000):
    lock = threading.Lock()
    state = {"started_at_utc": datetime.now(timezone.utc).isoformat(), "guard": "external Python socket connections and DNS denied",
             "scope": "this acceptance server process; not an OS-wide network audit", "denied": [], "control_probe_passed": False}
    original_connect, original_connect_ex = socket.socket.connect, socket.socket.connect_ex
    original_resolve = socket.getaddrinfo

    def local(host):
        if host in {None, "", "localhost"}:
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except (ValueError, TypeError):
            return False

    def deny(host):
        with lock:
            state["denied"].append({"host": str(host), "control_probe": host == "offline-control.invalid"})
            write_json(report, state)
        raise OSError("External connection disabled for offline acceptance")

    def connect(sock, address):
        if isinstance(address, tuple) and not local(address[0]):
            deny(address[0])
        return original_connect(sock, address)

    def connect_ex(sock, address):
        if isinstance(address, tuple) and not local(address[0]):
            deny(address[0])
        return original_connect_ex(sock, address)

    def resolve(host, *args, **kwargs):
        if not local(host):
            deny(host)
        return original_resolve(host, *args, **kwargs)

    socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, resolve
    try:
        socket.getaddrinfo("offline-control.invalid", 443)
    except OSError:
        state["control_probe_passed"] = True
    write_json(report, state)
    import uvicorn
    uvicorn.run("application.backend.app:app", host="127.0.0.1", port=port, workers=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    serve(args.report, args.port)


if __name__ == "__main__":
    main()
