"""Server discovery via UDP beacon."""

import json
import socket
import threading
import time
from typing import Callable

from game.constants import BEACON_PORT, DEFAULT_PORT


def discover_servers(timeout: float = 2.0) -> list[dict]:
    """
    Scan for game servers. Returns list of {host, port, players}.
    """
    results = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)

    try:
        sock.bind(("", 0))
        msg = json.dumps({"type": "DISCOVER"}).encode()

        # Send to localhost and broadcast
        for target in ["127.0.0.1", "255.255.255.255"]:
            try:
                sock.sendto(msg, (target, BEACON_PORT))
            except OSError:
                pass

        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
                try:
                    info = json.loads(data.decode())
                    if info.get("type") == "BEACON":
                        host = addr[0]
                        port = int(info.get("port", DEFAULT_PORT))
                        players = int(info.get("players", 0))
                        key = (host, port)
                        results[key] = {"host": host, "port": port, "players": players}
                except (json.JSONDecodeError, ValueError):
                    pass
            except socket.timeout:
                pass
            except (ConnectionResetError, OSError):
                break
    finally:
        sock.close()

    return list(results.values())


class ServerBeacon:
    """UDP beacon - announces server to clients."""

    def __init__(self, game_port: int, get_player_count: Callable[[], int]):
        self.game_port = game_port
        self.get_player_count = get_player_count
        self.sock: socket.socket | None = None
        self.running = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind(("", BEACON_PORT))
        self.sock.settimeout(0.5)
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        last_broadcast = 0
        while self.running and self.sock:
            try:
                # Handle DISCOVER
                try:
                    data, addr = self.sock.recvfrom(256)
                    try:
                        msg = json.loads(data.decode())
                        if msg.get("type") == "DISCOVER":
                            resp = json.dumps({
                                "type": "BEACON",
                                "port": self.game_port,
                                "players": self.get_player_count(),
                            }).encode()
                            self.sock.sendto(resp, addr)
                    except (json.JSONDecodeError, ValueError):
                        pass
                except socket.timeout:
                    pass

                # Broadcast every 1.5 sec
                now = time.time()
                if now - last_broadcast > 1.5:
                    last_broadcast = now
                    beacon = json.dumps({
                        "type": "BEACON",
                        "port": self.game_port,
                        "players": self.get_player_count(),
                    }).encode()
                    try:
                        self.sock.sendto(beacon, ("255.255.255.255", BEACON_PORT))
                    except OSError:
                        pass
                time.sleep(0.05)
            except OSError:
                break

    def stop(self) -> None:
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
