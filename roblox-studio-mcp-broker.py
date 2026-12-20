#!/usr/bin/env python3
"""Persistent bridge between Roblox Studio and OpenCode for the built-in MCP server.

Runs the single StudioMCP.exe WS host process inside Wine and exposes its
stdio MCP stream on a user-private Unix domain socket. Keeping a single
StudioMCP process avoids Wine/wineserver instability seen with multiple
proxy connections, while still allowing the relay client to reconnect.
"""
import os
import signal
import socket
import subprocess
import sys
import threading

RUNTIME = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
SOCK_PATH = os.path.join(RUNTIME, "roblox-studio-mcp.sock")
LOG_PATH = os.path.expanduser("~/.local/state/roblox-studio-mcp-host.log")
WRAPPER = "/home/slim/.local/bin/roblox-studio-mcp"

os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
try:
    os.unlink(SOCK_PATH)
except FileNotFoundError:
    pass

log = open(LOG_PATH, "ab", buffering=0)
host = subprocess.Popen(
    [WRAPPER],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=log,
    start_new_session=True,
    bufsize=0,
)

lock = threading.Lock()
active = None


def send_to_client(data: bytes) -> None:
    global active
    with lock:
        conn = active
    if conn is None:
        return
    try:
        conn.sendall(data)
    except OSError:
        with lock:
            if active is conn:
                active = None
        try:
            conn.close()
        except OSError:
            pass


def host_out_reader() -> None:
    fd = host.stdout.fileno()
    while True:
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        send_to_client(data)
    os._exit(1)


def client_worker(conn: socket.socket) -> None:
    global active
    with lock:
        old = active
        active = conn
    if old is not None and old is not conn:
        try:
            old.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            old.close()
        except OSError:
            pass
    try:
        while True:
            data = conn.recv(65536)
            if not data:
                break
            try:
                host.stdin.write(data)
                host.stdin.flush()
            except (BrokenPipeError, OSError):
                os._exit(1)
    except OSError:
        pass
    finally:
        with lock:
            if active is conn:
                active = None
        try:
            conn.close()
        except OSError:
            pass


def shutdown(signum=None, frame=None) -> None:
    try:
        os.killpg(host.pid, signal.SIGTERM)
    except Exception:
        pass
    try:
        os.unlink(SOCK_PATH)
    except OSError:
        pass
    sys.exit(0)


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(SOCK_PATH)
os.chmod(SOCK_PATH, 0o600)
server.listen(8)

threading.Thread(target=host_out_reader, daemon=True).start()

while True:
    conn, _ = server.accept()
    threading.Thread(target=client_worker, args=(conn,), daemon=True).start()
